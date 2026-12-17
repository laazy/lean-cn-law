import CnLaw.Kernel.LegalModel.Attributes
import CnLawNormVerify.Comparison
import CnLawNormVerify.Discovery
import CnLaw.Semantics.Shared.ActionVocabulary
import CnLaw.Generated.EditionHistory
import Lean.DeprecatedModule
import Lean.Linter.Deprecated
import Lean.Meta.RecExt
import Lean.Meta.Transform
import Lean.DeclarationRange
import Lean.Parser.Module

open Lean CnLaw CnLaw.LawSource CnLaw.LegalModel

private def validAnchor (p : Provision) (quote : String) : Bool :=
  (match p.law with
    | .registered id => !id.trimAscii.isEmpty
    | .pending key title => !key.trimAscii.isEmpty && !title.trimAscii.isEmpty) &&
  !p.edition.trimAscii.isEmpty && !p.paragraph.trimAscii.isEmpty && !quote.trimAscii.isEmpty

/-- Only positively registered edition families are enforced here; unknown families
remain in the migration inventory rather than being silently assigned a latest edition. -/
private def knownEdition (p : Provision) : Bool :=
  match p.law with
  | .pending _ _ => true
  | .registered id =>
    let validity := CnLaw.Generated.ValidityEvents.knownEditions.filter (·.instrument == id)
    let history := CnLaw.Generated.EditionHistory.reviewedChanges.flatMap (fun c =>
      (c.before ++ c.after).map (·.source.provision))
    let history := history.filter (·.law == p.law)
    (validity.isEmpty && history.isEmpty) || validity.any (·.key == p.edition) ||
      history.any (·.edition == p.edition)

private def unresolvedValidity (p : Provision) : Option (SourceText × String) :=
  CnLaw.Generated.ValidityEvents.unresolved.find? (fun row => row.1.provision == p)

/-- Detect only repeated cases of the authored fromEditions call. Compiled
rules alone lose the distinction between one retained case and many single
cases; inspecting the typed case list preserves it without parsing source
text. Different interpretation functions may be intentionally distinct. -/
private def redundantVersionCases (body : Expr) : MetaM (Array (Nat × Nat × Bool)) := do
  unless body.isAppOf ``LegalModel.Versioned.fromEditions do return #[]
  let some inputs := body.getAppArgs[6]? | return #[]
  let mut rest := inputs
  let mut cases : Array Expr := #[]
  repeat
    let row ← Meta.whnf rest
    if row.isAppOf ``List.nil then break
    unless row.isAppOf ``List.cons do return #[]
    let args := row.getAppArgs
    cases := cases.push args[1]!
    rest := args[2]!
  let mut result := #[]
  let sameField (field : Name) (a b : Expr) : MetaM Bool := do
    let x ← Meta.mkAppM field #[a]
    let y ← Meta.mkAppM field #[b]
    Meta.withTransparency .all (Meta.isDefEq x y)
  for i in [:cases.size] do
    for j in [i+1:cases.size] do
      let a := cases[i]!
      let b := cases[j]!
      if (← sameField ``LegalModel.Versioned.EditionCase.article a b) &&
          (← sameField ``LegalModel.Versioned.EditionCase.paragraph a b) &&
          (← sameField ``LegalModel.Versioned.EditionCase.quotation a b) &&
          (← sameField ``LegalModel.Versioned.EditionCase.parameters a b) then
        result := result.push (i,j,← sameField ``LegalModel.Versioned.EditionCase.describe a b)
  return result

private def ordinary (m : String) : Bool := m.startsWith "CnLaw.Semantics."

private def moduleOf (env : Environment) (n : Name) : String :=
  (env.getModuleIdxFor? n).map (fun i => env.header.moduleNames[i]!.toString) |>.getD ""

private def dependencies (env : Environment) (roots : Array Name) : Std.HashSet Name := Id.run do
  let mut todo := roots
  let mut seen : Std.HashSet Name := {}
  let mut i := 0
  while i < todo.size do
    let n := todo[i]!
    i := i + 1
    if seen.contains n || !ordinary (moduleOf env n) then continue
    seen := seen.insert n
    if let some c := env.find? n then
      todo := todo ++ c.type.getUsedConstants ++ (c.value?.map (·.getUsedConstants) |>.getD #[])
      match c with
      | .inductInfo d => todo := todo ++ d.ctors.toArray
      | .ctorInfo d => todo := todo.push d.induct
      | _ => pure ()
  return seen

/-- 覆盖法律判断的依赖遍历；不将单纯复用引文的另一模型算为判断依赖。 -/
private def meaningDependencies (env : Environment) (roots : Array Name)
    (references : ConstantInfo → MetaM (Array Name) := modelMeaningReferences) :
    MetaM (Std.HashSet Name) := do
  let mut todo := roots
  let mut seen : Std.HashSet Name := {}
  let mut i := 0
  while i < todo.size do
    let n := todo[i]!
    i := i + 1
    if seen.contains n || !ordinary (moduleOf env n) then continue
    seen := seen.insert n
    if let some c := env.find? n then
      todo := todo ++ (← references c)
      match c with
      | .inductInfo d => todo := todo ++ d.ctors.toArray
      | .ctorInfo d => todo := todo.push d.induct
      | _ => pure ()
  return seen

/-- Trim Unicode whitespace at the edges only. Chinese catalog entries can have
ideographic or non-breaking spaces copied from the original document. -/
private def trimLawLabel (s : String) : String :=
  let ws := fun (c : Char) =>
    let n := c.toNat
    (9 ≤ n && n ≤ 13) || n == 32 || n == 0x85 || n == 0xA0 || n == 0x1680 ||
      (0x2000 ≤ n && n ≤ 0x200A) || n == 0x2028 || n == 0x2029 ||
      n == 0x202F || n == 0x205F || n == 0x3000
  ((s.dropWhile ws).dropEndWhile ws).toString

private def normalizeLawTitle (s : String) : String :=
  let s := trimLawLabel s
  let s := match s.dropPrefix? "《", s.dropSuffix? "》" with
    | some rest, some _ =>
      match rest.toString.dropSuffix? "》" with
      | some inner => trimLawLabel inner.toString
      | none => s
    | _, _ => s
  (s.replace "(" "（").replace ")" "）"

/-- Reject `.pending` keys or exact official titles that already match a registered
instrument, preventing silent bypass of edition, family, validity, and snapshot checks. -/
private def registeredPendingDiagnostic? (registeredIds : Std.HashSet String)
    (registeredTitles : Std.HashMap String (List String)) (p : Provision) : Option String :=
  match p.law with
  | .pending key title =>
    let trimmedKey := trimLawLabel key
    if registeredIds.contains trimmedKey then
      some s!"law '{trimmedKey}' is already registered; use LawIdentity.registered \"{trimmedKey}\" instead of .pending"
    else
      let normTitle := normalizeLawTitle title
      if let some ids := registeredTitles.get? normTitle then
        some s!"law '{trimLawLabel title}' is already registered as {String.intercalate " / " ids}; use LawIdentity.registered instead of .pending"
      else none
  | .registered _ => none

private def isDefnInfo (env : Environment) (d : Name) : Bool :=
  match env.find? d with
  | some (.defnInfo _) => true
  | _ => false

/-- Collect constants in `e` while unfolding non-model reducible aliases in
`CnLaw.Semantics`, entering binders safely and tracking unfolded names so
neither deep ASTs nor `abbrev` aliases can hide bound `@[legal_model]` refs. -/
private partial def collectExpandedConstants (env : Environment) (e : Expr)
    (unfolded : Std.HashSet Name := {}) : MetaM (Std.HashSet Name) := do
  let e := e.consumeMData
  match e with
  | .const name _ =>
    if ordinary (moduleOf env name) && !modelTag.hasTag env name && !unfolded.contains name then
      if ← isReducible name then
        if let some next ← Meta.unfoldDefinition? e then
          return ← collectExpandedConstants env next (unfolded.insert name)
    return ({} : Std.HashSet Name).insert name
  | .app .. =>
    let fn := e.getAppFn
    if let some name := fn.constName? then
      if ordinary (moduleOf env name) && !modelTag.hasTag env name && !unfolded.contains name then
        if ← isReducible name then
          if let some next ← Meta.unfoldDefinition? e then
            return ← collectExpandedConstants env next (unfolded.insert name)
    let mut acc ← collectExpandedConstants env fn unfolded
    for arg in e.getAppArgs do
      let sub ← collectExpandedConstants env arg unfolded
      acc := sub.fold (fun s k => s.insert k) acc
    return acc
  | .lam name dom body bi =>
    let dSet ← collectExpandedConstants env dom unfolded
    let bSet ← Meta.withLocalDecl name bi dom fun fvar =>
      collectExpandedConstants env (body.instantiate1 fvar) unfolded
    return bSet.fold (fun s k => s.insert k) dSet
  | .forallE name dom body bi =>
    let dSet ← collectExpandedConstants env dom unfolded
    let bSet ← Meta.withLocalDecl name bi dom fun fvar =>
      collectExpandedConstants env (body.instantiate1 fvar) unfolded
    return bSet.fold (fun s k => s.insert k) dSet
  | .letE name ty val body _ =>
    let tSet ← collectExpandedConstants env ty unfolded
    let vSet ← collectExpandedConstants env val unfolded
    let bSet ← Meta.withLetDecl name ty val fun fvar =>
      collectExpandedConstants env (body.instantiate1 fvar) unfolded
    let acc := vSet.fold (fun s k => s.insert k) tSet
    return bSet.fold (fun s k => s.insert k) acc
  | .proj _ _ b => collectExpandedConstants env b unfolded
  | _ => return {}

private partial def unfoldSemanticsRuleHead (env : Environment)
    (directRuleCompDefs : Std.HashSet Name) (unfolded : Std.HashSet Name)
    (e : Expr) : MetaM (Expr × Std.HashSet Name) := do
  let e := e.consumeMData
  let fn := e.getAppFn
  -- Inspect a locally abstracted comparison at its call site, with its actual
  -- predicates. An identity wrapper can also hide the head of an application.
  if e.isApp then
    let reduced ← match fn with
      | .lam .. => pure (some fn)
      | .mdata _ b => pure (some b)
      | .letE _ _ v b _ => pure (some (b.instantiate1 v))
      | .fvar id => id.getValue?
      | .const ``id _ => Meta.unfoldDefinition? fn
      | _ => pure none
    if let some f := reduced then
      return ← unfoldSemanticsRuleHead env directRuleCompDefs unfolded (f.beta e.getAppArgs)
  if let some name := fn.constName? then
    if ordinary (moduleOf env name) && !unfolded.contains name then
      let shouldUnfold ← do
        if ← isReducible name then pure true
        else if isDefnInfo env name && !directRuleCompDefs.isEmpty then
          pure ((dependencies env #[name]).toList.any directRuleCompDefs.contains)
        else pure false
      if shouldUnfold then
        if let some next ← Meta.unfoldDefinition? e then
          return ← unfoldSemanticsRuleHead env directRuleCompDefs (unfolded.insert name) next
  return (e, unfolded)

/-- Compute the effective predicate before checking references. Unused let values
and discarded arguments are not evidence that a rule decides the result. Expand
non-model abbreviations, preserving the identity of actual rule definitions. -/
private def normalizeRulePredicate (env : Environment) (e : Expr) : MetaM Expr :=
  Meta.transform e (pre := fun t => do
    match t with
    | .mdata _ b => return .visit b
    | .letE _ _ v b _ => return .visit (b.instantiate1 v)
    | .fvar id =>
      if let some v ← id.getValue? then return .visit v
    | .const d _ =>
      if d == ``id || (ordinary (moduleOf env d) && !modelTag.hasTag env d && !env.isProjectionFn d &&
          (← isReducible d) && !(← Meta.isRecursiveDefinition d)) then
        if let some v ← Meta.unfoldDefinition? t then return .visit v
    | _ => pure ()
    return .continue)
    (post := fun t => return if t.isHeadBetaTarget then .visit t.headBeta else .done t)

private partial def stripMData (e : Expr) : Expr :=
  match e with
  | .mdata _ b => stripMData b
  | .app f a => .app (stripMData f) (stripMData a)
  | .lam n d b bi => .lam n (stripMData d) (stripMData b) bi
  | .forallE n d b bi => .forallE n (stripMData d) (stripMData b) bi
  | .letE n t v b nd => .letE n (stripMData t) (stripMData v) (stripMData b) nd
  | .proj s i b => .proj s i (stripMData b)
  | _ => e

private def isMetadataProjectionName (n : Name) : Bool :=
  n == ``LegalModel.reading || n == ``LegalModel.provision ||
  n == ``LegalModel.quotation || n == ``LegalModel.supporting ||
  n == ``CnLaw.Interpretation.Candidate.id || n == ``CnLaw.Interpretation.Candidate.provisionId ||
  n == ``CnLaw.Interpretation.Candidate.methods || n == ``CnLaw.Interpretation.Candidate.basis ||
  n == ``CnLaw.Interpretation.Candidate.status || n == ``CnLaw.Interpretation.Candidate.isCurrent

private def isMetadataField (s : Name) (idx : Nat) : Bool :=
  (s == ``LegalModel && idx == 0) || (s == ``CnLaw.Interpretation.Candidate && idx < 5)

/-- A parameter used only for its metadata does not supply a rule. -/
private def usesRuleParam (e : Expr) (params : Array FVarId) : Bool :=
  !params.isEmpty && (e.findExt? fun t =>
    if !t.hasFVar then .done else
    match t with
    | .fvar id => if params.contains id then .found else .done
    | .proj s idx _ => if isMetadataField s idx then .done else .visit
    | .app .. => if t.getAppFn.constName?.any isMetadataProjectionName then .done else .visit
    | _ => .visit).isSome

/-- Collect modeled rule constants in `CnLaw.Semantics`, ignoring non-judgment
metadata projections (such as `LegalModel.quotation` or `Candidate.status`). -/
private partial def collectSemanticsRuleConstants (env : Environment) (e : Expr) : Array Name :=
  match e with
  | .mdata _ b => collectSemanticsRuleConstants env b
  | .const d _ =>
    if ordinary (moduleOf env d) && !env.isProjectionFn d && isDefnInfo env d then #[d] else #[]
  | .proj s idx b =>
    if isMetadataField s idx then #[]
    else collectSemanticsRuleConstants env b
  | .app .. =>
    let fn := e.getAppFn
    if fn.constName?.any isMetadataProjectionName then #[]
    else
      let fromFn := collectSemanticsRuleConstants env fn
      e.getAppArgs.foldl (fun acc a => acc ++ collectSemanticsRuleConstants env a) fromFn
  | .lam _ d b _ | .forallE _ d b _ =>
    collectSemanticsRuleConstants env d ++ collectSemanticsRuleConstants env b
  | .letE _ t v b _ =>
    collectSemanticsRuleConstants env t ++ collectSemanticsRuleConstants env v ++
      collectSemanticsRuleConstants env b
  | _ => #[]

/-- Apply the same metadata exclusion inside helper definitions as at the
comparison site. Keep the existing field-aware traversal for models. -/
private def comparisonReferences (env : Environment) (c : ConstantInfo) : MetaM (Array Name) := do
  if let .defnInfo d := c then
    let ty ← Meta.whnf d.type
    unless ty.isAppOf ``LegalModel || ty.isAppOf ``LegalModel.Versioned do
      return collectSemanticsRuleConstants env (← normalizeRulePredicate env d.value)
  modelMeaningReferences c

private partial def collectFVars (e : Expr) : Std.HashSet FVarId :=
  match e with
  | .fvar id => ({} : Std.HashSet FVarId).insert id
  | .mdata _ b | .proj _ _ b => collectFVars b
  | .app f a => (collectFVars f).fold (fun s k => s.insert k) (collectFVars a)
  | .lam _ d b _ | .forallE _ d b _ => (collectFVars d).fold (fun s k => s.insert k) (collectFVars b)
  | .letE _ t v b _ =>
    let s := (collectFVars t).fold (fun s k => s.insert k) (collectFVars v)
    s.fold (fun acc k => acc.insert k) (collectFVars b)
  | _ => {}

private def isRuleParamType (ty : Expr) : MetaM Bool := do
  let ty ← Meta.whnf ty
  if ty.isAppOf ``CnLaw.Interpretation.Candidate || ty.isAppOf ``LegalModel ||
      ty.isAppOf ``LegalModel.Versioned then
    return true
  if ty.isForall then
    return ← Meta.forallTelescope ty fun _ ret => return (← Meta.whnf ret).isProp
  return false

private def isCallableOrBoundRuleDecl (env : Environment) (covered : Std.HashSet Name)
    (d : Name) : MetaM Bool := do
  if covered.contains d && modelTag.hasTag env d && isDefnInfo env d then
    return true
  let some (.defnInfo info) := env.find? d | return false
  let ty ← Meta.whnf info.type
  return ty.isForall || ty.isAppOf ``CnLaw.Interpretation.Candidate ||
    ty.isAppOf ``LegalModel || ty.isAppOf ``LegalModel.Versioned

private def isKernelRuleDispatcher (env : Environment) (e : Expr) : Bool :=
  let fn := e.getAppFn
  match fn with
  | .const n _ =>
    (n == ``LegalModel.expected || n == ``LegalModel.Versioned.expectedAt ||
      n == ``LegalModel.Versioned.expectedAt? || n == ``LegalModel.expectedAtEdition? ||
      n == ``LegalModel.expectedAtSupportedEdition || n == ``CnLaw.Interpretation.Candidate.holds) &&
    e.getAppArgs.any (fun a => !(collectSemanticsRuleConstants env a).isEmpty)
  | .proj s idx b =>
    ((s == ``LegalModel && idx == 1) || (s == ``CnLaw.Interpretation.Candidate && idx == 6)) &&
    !(collectSemanticsRuleConstants env b).isEmpty
  | _ => false

/-- Extract maximal modeled rule call expressions and whether the case variable `xId`
appears outside those modeled calls (e.g., an unmodeled inline field predicate). -/
private partial def analyzeRuleBody (env : Environment) (xId : FVarId)
    (e : Expr) : Array Expr × Bool :=
  let e := e.consumeMData
  if isKernelRuleDispatcher env e then
    (#[stripMData e], false)
  else match e with
  | .fvar id => (#[], id == xId)
  | .const d _ =>
    if ordinary (moduleOf env d) && !env.isProjectionFn d && isDefnInfo env d then
      (#[stripMData e], false)
    else (#[], false)
  | .proj s idx b =>
    if isMetadataField s idx then
      (#[], false)
    else analyzeRuleBody env xId b
  | .app .. =>
    let fn := e.getAppFn
    if fn.constName?.any isMetadataProjectionName then (#[], false)
    else if fn.constName?.any (fun d =>
        ordinary (moduleOf env d) && !env.isProjectionFn d && isDefnInfo env d) then
      (#[stripMData e], false)
    else
      let (fnCalls, fnOut) := analyzeRuleBody env xId fn
      e.getAppArgs.foldl (fun (calls, out) a =>
        let (c, o) := analyzeRuleBody env xId a
        (calls ++ c, out || o)) (fnCalls, fnOut)
  | .lam _ d b _ | .forallE _ d b _ =>
    let (dc, do_) := analyzeRuleBody env xId d
    let (bc, bo) := analyzeRuleBody env xId b
    (dc ++ bc, do_ || bo)
  | .letE _ t v b _ =>
    let (tc, to_) := analyzeRuleBody env xId t
    let (vc, vo) := analyzeRuleBody env xId v
    let (bc, bo) := analyzeRuleBody env xId b
    (tc ++ vc ++ bc, to_ || vo || bo)
  | _ => (#[], false)

private def sameExprSet (a b : Array Expr) : Bool :=
  a.all (fun x => b.any (· == x)) && b.all (fun y => a.any (· == y))

private def mayMentionRuleComparison (env : Environment)
    (directRuleCompDefs : Std.HashSet Name) (e : Expr) : Bool :=
  let direct := e.getUsedConstants
  if direct.contains ``CnLaw.Interpretation.DisagreeOn ||
      direct.contains ``CnLaw.Interpretation.EquivalentOn then true
  else if directRuleCompDefs.isEmpty then false
  else
    let deps := dependencies env direct
    deps.toList.any directRuleCompDefs.contains

private partial def decoupledRuleComparisonSides (env : Environment)
    (covered : Std.HashSet Name) (directRuleCompDefs : Std.HashSet Name)
    (moduleHasRoots : Bool) (ruleFVars : Array FVarId) (isPositive : Bool)
    (unfolded : Std.HashSet Name) (e : Expr) : MetaM (Array String) := do
  let (e, unfolded) ← unfoldSemanticsRuleHead env directRuleCompDefs unfolded e
  match e with
  | .forallE name domain body bi =>
    let domIsProp ← try Meta.isProp domain catch _ => pure false
    let fromDom ← decoupledRuleComparisonSides env covered directRuleCompDefs moduleHasRoots
      ruleFVars (if domIsProp then !isPositive else isPositive) unfolded domain
    let isParam ← if domIsProp then pure false else isRuleParamType domain
    Meta.withLocalDecl name bi domain fun fvar => do
      let nextFVars := if isParam then ruleFVars.push fvar.fvarId! else ruleFVars
      return fromDom ++ (← decoupledRuleComparisonSides env covered directRuleCompDefs
        moduleHasRoots nextFVars isPositive unfolded (body.instantiate1 fvar))
  | .lam name domain body bi =>
    let domIsProp ← try Meta.isProp domain catch _ => pure false
    let fromDom ← decoupledRuleComparisonSides env covered directRuleCompDefs moduleHasRoots
      ruleFVars isPositive unfolded domain
    let isParam ← if domIsProp then pure false else isRuleParamType domain
    Meta.withLocalDecl name bi domain fun fvar => do
      let nextFVars := if isParam then ruleFVars.push fvar.fvarId! else ruleFVars
      return fromDom ++ (← decoupledRuleComparisonSides env covered directRuleCompDefs
        moduleHasRoots nextFVars isPositive unfolded (body.instantiate1 fvar))
  | .letE _ ty val body _ =>
    let fromTy ← decoupledRuleComparisonSides env covered directRuleCompDefs moduleHasRoots
      ruleFVars isPositive unfolded ty
    -- A bound proposition can be used under negation or as an antecedent.
    -- Its polarity is determined by each occurrence in the body.
    return fromTy ++ (← decoupledRuleComparisonSides env covered directRuleCompDefs
      moduleHasRoots ruleFVars isPositive unfolded (body.instantiate1 val))
  | .mdata _ b | .proj _ _ b =>
    decoupledRuleComparisonSides env covered directRuleCompDefs moduleHasRoots
      ruleFVars isPositive unfolded b
  | .app .. =>
    let mut issues : Array String := #[]
    let fn := e.getAppFn
    let args := e.getAppArgs
    if fn.isConstOf ``Not && args.size == 1 then
      return ← decoupledRuleComparisonSides env covered directRuleCompDefs moduleHasRoots
        ruleFVars (!isPositive) unfolded args[0]!
    if fn.isConstOf ``Iff && args.size == 2 then
      let left ← decoupledRuleComparisonSides env covered directRuleCompDefs moduleHasRoots
        ruleFVars false unfolded args[0]!
      let right ← decoupledRuleComparisonSides env covered directRuleCompDefs moduleHasRoots
        ruleFVars false unfolded args[1]!
      return left ++ right
    if (fn.isConstOf ``CnLaw.Interpretation.DisagreeOn ||
        fn.isConstOf ``CnLaw.Interpretation.EquivalentOn) && args.size >= 4 then
      let isDisagree := fn.isConstOf ``CnLaw.Interpretation.DisagreeOn
      let kind := if isDisagree then "DisagreeOn" else "EquivalentOn"
      let caseTy := args[0]!
      let domExpr ← normalizeRulePredicate env args[1]!
      let domFVars := collectFVars domExpr
      let effRuleFVars := ruleFVars.filter (fun id => !domFVars.contains id)
      let leftExpr ← normalizeRulePredicate env args[2]!
      let rightExpr ← normalizeRulePredicate env args[3]!
      let leftByParam := usesRuleParam leftExpr effRuleFVars
      let rightByParam := usesRuleParam rightExpr effRuleFVars
      let leftConsts := collectSemanticsRuleConstants env leftExpr
      let rightConsts := collectSemanticsRuleConstants env rightExpr
      let leftGrounded ← if leftByParam then pure true
        else leftConsts.anyM (isCallableOrBoundRuleDecl env covered)
      let rightGrounded ← if rightByParam then pure true
        else rightConsts.anyM (isCallableOrBoundRuleDecl env covered)
      unless leftGrounded do
        issues := issues.push s!"{kind} left rule predicate does not reference a modeled rule definition in CnLaw.Semantics"
      unless rightGrounded do
        issues := issues.push s!"{kind} right rule predicate does not reference a modeled rule definition in CnLaw.Semantics"
      if leftGrounded && rightGrounded && moduleHasRoots && !leftByParam && !rightByParam then
        let pairConsts := (leftConsts ++ rightConsts).toList.eraseDups.toArray
        let pairDeps ← meaningDependencies env pairConsts (comparisonReferences env)
        let reachesBound := pairDeps.toList.any fun k =>
          covered.contains k && modelTag.hasTag env k && isDefnInfo env k
        unless reachesBound do
          issues := issues.push s!"{kind} compares two predicates that neither directly nor transitively depend on any bound LegalModel rule"
      if isDisagree && isPositive && leftGrounded && rightGrounded && !leftByParam && !rightByParam then
        let sameCallIssue ← Meta.withLocalDeclD `x caseTy fun x => do
          let body₁ := (mkApp leftExpr x).headBeta
          let body₂ := (mkApp rightExpr x).headBeta
          let (calls₁, out₁) := analyzeRuleBody env x.fvarId! body₁
          let (calls₂, out₂) := analyzeRuleBody env x.fvarId! body₂
          if !calls₁.isEmpty && sameExprSet calls₁ calls₂ &&
              (out₁ || out₂ || stripMData body₁ == stripMData body₂) then
            return some "DisagreeOn compares the exact same modeled rule call(s) with unmodeled inline predicates instead of two distinct modeled rules or candidate readings"
          return none
        if let some msg := sameCallIssue then
          issues := issues.push msg
    issues := issues ++ (← decoupledRuleComparisonSides env covered directRuleCompDefs
      moduleHasRoots ruleFVars isPositive unfolded fn)
    for arg in args do
      issues := issues ++ (← decoupledRuleComparisonSides env covered directRuleCompDefs
        moduleHasRoots ruleFVars isPositive unfolded arg)
    return issues
  | _ => return #[]

/-- Finite constructor heads of a nonrecursive authored sum; values of payloads
are checked by explicit source-bound slices, not inferred from constructor names. -/
private def enumerationConstructors (n : Name) : MetaM (List Name) := do
  let some (.inductInfo d) := (← getEnv).find? n | return []
  if d.numParams != 0 || d.numIndices != 0 || !d.type.isSort || d.type == mkSort .zero then return []
  if d.isRec || isStructure (← getEnv) n then return []
  if d.ctors.length == 1 && (← getConstInfoCtor d.ctors.head!).numFields != 0 then return []
  return d.ctors

/-- Follow the values inside constructor fields (including products), not
type parameters or mere mentions in source. This preserves role/value pairing
in a single legal mapping while exposing its nested enum constructors. -/
private partial def valueConstructorNames (e : Expr) : MetaM (List (Name × Expr)) := do
  if ← Meta.isProof e then return []
  let e ← Meta.whnf e
  let some name := e.getAppFn.constName? | return []
  let some (.ctorInfo ctor) := (← getEnv).find? name | return []
  let own := if modelTag.hasTag (← getEnv) ctor.induct &&
      !(← enumerationConstructors ctor.induct).isEmpty then [(name,e)] else []
  let fields := e.getAppArgs.extract ctor.numParams (ctor.numParams + ctor.numFields)
  return own ++ (← fields.toList.mapM valueConstructorNames).flatten

/-- Reduce the actual modeled slice, not the string table or an all-constructors default. -/
private partial def listConstructorValues (e : Expr) : MetaM (List (Name × Expr)) := do
  let e ← Meta.whnf e
  if e.isAppOf ``List.nil then return []
  unless e.isAppOf ``List.cons do throwError "cannot reduce enumeration slice: {e}"
  let args := e.getAppArgs
  return (← valueConstructorNames args[1]!) ++ (← listConstructorValues args[2]!)

/-- Follow genuine typed identity projections to their raw canonical definition.
Do not identify independent raw keys just because their evaluated strings agree. -/
private partial def organizationOrigins (kind n : Name) (visited : List Name := []) :
    MetaM (List Name) := do
  if visited.contains n then return []
  let env ← getEnv
  let some info := env.find? n | return []
  let refs ← modelMeaningReferences info
  let ctor := if kind == ``CnLaw.Organization.OrgId then ``CnLaw.Organization.OrgId.mk
    else ``CnLaw.Organization.OrgType.mk
  let mut result := if refs.contains ctor then [n] else []
  for d in refs.toList.eraseDups do
    if let some c := env.find? d then
      let ty ← Meta.whnf c.type
      let related ← if ty.isAppOf ``LegalModel then
          pure ((← Meta.whnf ty.getAppArgs[0]!).isConstOf kind)
        else pure (ty.isConstOf kind)
      if related then
        result := result ++ (← organizationOrigins kind d (n :: visited))
  return result.eraseDups

/-- Read explicit source mapping entries from the compiled declaration.
The audit does not scan legal strings or infer roles from constructor names. -/
private partial def enumerationEntries (e : Expr) : MetaM (List (Expr × Expr)) := do
  let e ← Meta.whnf e
  if e.isAppOf ``List.nil then return []
  unless e.isAppOf ``List.cons do throwError "cannot reduce source mapping entries"
  let args := e.getAppArgs
  let pair ← Meta.whnf args[1]!
  unless pair.isAppOf ``Prod.mk do throwError "cannot reduce mapping entry"
  let fields := pair.getAppArgs
  return (fields[2]!,fields[3]!) :: (← enumerationEntries args[2]!)

private partial def listValues (e : Expr) : MetaM (List Expr) := do
  let e ← Meta.whnf e
  if e.isAppOf ``List.nil then return []
  unless e.isAppOf ``List.cons do throwError "cannot reduce mapped organization values"
  let fields := e.getAppArgs
  return fields[1]! :: (← listValues fields[2]!)

/-- Inspect the actual type arguments of the common scoped edition mechanism.
A type name, a year in a constructor name, or a date constant alone is not a
legal-version identity. -/
private partial def selectionTypes (e : Expr) : List Name :=
  let own := if e.isAppOf ``CnLaw.Edition.Selection then
      (e.getAppArgs[0]?.bind Expr.constName?).toList
    else []
  own ++ match e with
    | .app f a => selectionTypes f ++ selectionTypes a
    | .lam _ t b _ | .forallE _ t b _ => selectionTypes t ++ selectionTypes b
    | .letE _ t v b _ => selectionTypes t ++ selectionTypes v ++ selectionTypes b
    | .mdata _ b => selectionTypes b
    | .proj _ _ b => selectionTypes b
    | _ => []

private structure FamilyOwner where
  moduleName : String
  declaration : Name
  identityType : Name
  instrument : String
  keys : List String
  titlesPresent : Bool

/-- Inspect an actual function input type, not a year string or supporting quote.
A singleton explicit selection is single-version; only closed, identified scope
lists are counted. Unknown dependent scopes are not guessed. -/
private unsafe def crossVersionDomain (families : Array FamilyOwner)
    (domain : Expr) (fuel : Nat := 12) : MetaM (Option Name) := do
  if fuel == 0 then return none
  if domain.isAppOf ``CnLaw.Edition.Selection then
    let args := domain.getAppArgs
    let some identity := args[0]?.bind Expr.constName? | return none
    unless families.any (·.identityType == identity) do return none
    let some versions := args[1]? | return none
    if versions.hasFVar || versions.hasLooseBVars || versions.hasMVar then return none
    let unique ← Meta.mkAppM ``List.eraseDups #[versions]
    let count ← Meta.mkAppM ``List.length #[unique]
    if (← Meta.evalExpr Nat (mkConst ``Nat) count) > 1 then return some identity
    return none
  if let some identity := domain.constName? then
    if families.any (fun f => f.identityType == identity && f.keys.length > 1) then
      return some identity
  if let some expanded ← Meta.unfoldDefinition? domain then
    return ← crossVersionDomain families expanded (fuel - 1)
  return none

/-- Follow function inputs, including functions stored in a product or model;
an output-only edition lookup and provenance strings are not cross-version judgments. -/
private unsafe def crossVersionInputs (families : Array FamilyOwner)
    (type : Expr) : MetaM (List Name) := do
  let type ← Meta.whnf type
  match type with
  | .forallE name domain body binder =>
    let own ← crossVersionDomain families domain
    let nested ← crossVersionInputs families domain
    let later ← Meta.withLocalDecl name binder domain fun v =>
      crossVersionInputs families (body.instantiate1 v)
    return own.toList ++ nested ++ later
  | _ =>
    if type.isAppOf ``LegalModel || type.isAppOf ``Prod ||
        type.isAppOf ``Option || type.isAppOf ``List then
      return (← type.getAppArgs.toList.mapM (crossVersionInputs families)).flatten
    return []

/-- A model's own value graph must use a versioned rule lookup. Merely
mentioning a family, a supported input type or a fixed case is not dispatch. -/
private def usesVersionedDispatch (env : Environment) (root : Name) : Bool := Id.run do
  let dispatch := #[``LegalModel.Versioned.expectedAt, ``LegalModel.Versioned.expectedAt?, ``LegalModel.Versioned.ruleAt,
    ``LegalModel.Versioned.ruleAt?, ``LegalModel.expectedAtSupportedEdition,
    ``LegalModel.ruleAtSupportedEdition, ``LegalModel.expectedAtEdition?, ``LegalModel.ruleAtEdition?]
  let mut todo := #[root]
  let mut seen : Std.HashSet Name := {}
  let mut i := 0
  while i < todo.size do
    let n := todo[i]!
    i := i + 1
    if seen.contains n || !ordinary (moduleOf env n) then continue
    seen := seen.insert n
    if let some info := env.find? n then
      if let some body := info.value? then
        let refs := body.getUsedConstants
        if dispatch.any refs.contains then return true
        todo := todo ++ refs
  return false

/-- Detect literal legal identity reconstruction in the authored expression.
Do not unfold the shared family constructor or infer legal identity from a date. -/
private partial def literalSourceIdentities (e : Expr) : MetaM (List String) := do
  let literal (arg : Option Expr) : MetaM (List String) := do
    let some arg := arg | return []
    if arg.hasLooseBVars || arg.hasFVar then return []
    -- Preserve literal syntax before reduction: whnf can expand String literals.
    let rec resolve (arg : Expr) (fuel : Nat) : MetaM (List String) := do
      match arg, fuel with
      | .lit (.strVal law), _ => return [law]
      | .const n _, fuel + 1 =>
        match (← getEnv).find? n with
        | some (.defnInfo info) => resolve info.value fuel
        | _ => return []
      | _, _ => return []
    resolve arg 8
  let own ←
    if e.isAppOf ``Provision.mk then
      match e.getAppArgs[0]? with
      | some law => if law.isAppOf ``LawIdentity.registered then literal law.getAppArgs[0]? else pure []
      | none => pure []
    else if e.isAppOf ``CnLaw.Edition.Reference.mk then literal e.getAppArgs[0]?
    else pure []
  let rest ← match e with
    | .app f a => do
      pure ((← literalSourceIdentities f) ++ (← literalSourceIdentities a))
    | .lam _ t b _ | .forallE _ t b _ => do
      pure ((← literalSourceIdentities t) ++ (← literalSourceIdentities b))
    | .letE _ t v b _ => do
      pure ((← literalSourceIdentities t) ++ (← literalSourceIdentities v) ++
        (← literalSourceIdentities (b.instantiate1 v)))
    | .mdata _ b | .proj _ _ b => literalSourceIdentities b
    | _ => pure []
  return own ++ rest

private def familyEditionKnown (families : Array FamilyOwner) (p : Provision) : Bool :=
  match p.law with
  | .pending .. => true
  | .registered law =>
    let owners := families.filter (·.instrument == law)
    owners.isEmpty || owners.any (fun owner => owner.keys.contains p.edition)

private def editionFamilyProblems (env : Environment) (families : Array FamilyOwner)
    (decl : Name) (related : List LawIdentity) : List Name := Id.run do
  let deps := dependencies env #[decl]
  let mut used : Std.HashSet Name := {}
  for dep in deps do
    if let some info := env.find? dep then
      let refs := info.type.getUsedConstants ++ (info.value?.map (·.getUsedConstants) |>.getD #[])
      for f in families do
        if refs.contains f.identityType then used := used.insert f.identityType
      let selected := selectionTypes info.type ++ (info.value?.map selectionTypes |>.getD [])
      for t in selected do
        if ordinary (moduleOf env t) then used := used.insert t
  return used.toList.filter (fun identity =>
    match (families.filter (·.identityType == identity)).toList with
    | [f] => !((families.filter (·.instrument == f.instrument)).size == 1 &&
        related.contains (.registered f.instrument))
    | _ => true)

private def hasRegisteredIdentity (laws : List LawIdentity) : Bool :=
  laws.any (fun law => match law with | .registered _ => true | .pending .. => false)

private def itemPathMismatch (source : SourceText)
    (structures : List NormSemanticsPilot.SourceStructure) : Option String := do
  let path ← NormSemanticsPilot.expectedSingleItemPath? source structures
  let expected := String.intercalate "." (path.map toString)
  if source.provision.paragraph == expected then none
  else some s!"printed item source must use verified structural path {expected}, not {source.provision.paragraph}"

unsafe def auditSemantics (modules : List String) (sourceRoot : String := ".") (advisory : Bool := false) (strictValidity : Bool := false)
    (structures : List NormSemanticsPilot.SourceStructure := [])
    (completeSources : List NormSemanticsPilot.CompleteSourceEvidence := [])
    (newGateAdvisory : Bool := false)
    (registeredCatalog : List (String × String) := [])
    (antiBypassAdvisory : Bool := false) : MetaM Unit := do
  let env ← getEnv
  -- Keep the original iteration order. Membership is queried for every
  -- declaration in the environment, including unrelated imported libraries.
  let selectedModules := Std.HashSet.ofList modules
  let mut errors : Array String := #[]
  let mut roots : Array Name := #[]
  let mut incomplete : Std.HashMap String (Array String) := {}
  let mut validityIncomplete : Std.HashMap String (Array String) := {}
  let mut newOrganizationIssues : Std.HashMap String (Array String) := {}
  let mut antiBypassIssues : Std.HashMap String (Array String) := {}
  let mut strictErrors : Array String := #[]
  let mut families : Array FamilyOwner := #[]
  for i in [:env.header.moduleNames.size] do
    let m := env.header.moduleNames[i]!.toString
    if !ordinary m then continue
    for decl in editionFamilyTag.ext.getModuleEntries env i do
      let ty ← Meta.whnf (← getConstInfo decl).type
      let some identity := ty.getAppArgs[0]?.bind Expr.constName? | do
        if selectedModules.contains m then
          validityIncomplete := validityIncomplete.insert m
            ((validityIncomplete.getD m #[]).push
              s!"{decl}: legal_edition_family requires a named identity type, not an applied or anonymous type")
        continue
      let instrument ← Meta.evalExpr String (mkConst ``String)
        (← Meta.mkAppM ``CnLaw.Edition.Family.instrument #[mkConst decl])
      let keys ← Meta.evalExpr (List String) (mkApp (mkConst ``List [0]) (mkConst ``String))
        (← Meta.mkAppM ``CnLaw.Edition.Family.keys #[mkConst decl])
      let titles ← Meta.evalExpr (List CnLaw.Edition.NamedReference)
        (mkApp (mkConst ``List [0]) (mkConst ``CnLaw.Edition.NamedReference))
        (← Meta.mkAppM ``CnLaw.Edition.Family.namedReferences #[mkConst decl])
      let evidence ← Meta.evalExpr Bool (mkConst ``Bool)
        (← Meta.mkAppM ``CnLaw.Edition.Family.pinnedEvidenceValid #[mkConst decl])
      unless evidence do
        let message := s!"{decl}: pinned edition evidence must identify distinct registered editions of this instrument"
        validityIncomplete := validityIncomplete.insert m
          ((validityIncomplete.getD m #[]).push message)
      families := families.push ⟨m, decl, identity, instrument, keys,
        titles.all (fun n => !n.title.trimAscii.isEmpty)⟩
  for family in families do
    unless selectedModules.contains family.moduleName do continue
    let duplicate := families.any (fun f =>
      (f.instrument == family.instrument || f.identityType == family.identityType) &&
        f.declaration != family.declaration)
    let namedIdentity := match env.find? family.identityType with
      | some (.inductInfo _) => true
      | _ => false
    unless namedIdentity &&
        moduleOf env family.identityType == family.moduleName &&
        !family.instrument.trimAscii.isEmpty &&
        family.keys.all (fun k => !k.trimAscii.isEmpty) && family.titlesPresent && !duplicate do
      let message := s!"{family.declaration}: edition identity must have one owning module for {family.instrument}"
      validityIncomplete := validityIncomplete.insert family.moduleName
        ((validityIncomplete.getD family.moduleName #[]).push message)
  let mut registeredInstruments : Std.HashSet String := {}
  let mut registeredTitles : Std.HashMap String (List String) := {}
  let addRegisteredTitle (m : Std.HashMap String (List String)) (id title : String) :=
    let norm := normalizeLawTitle title
    if norm.isEmpty then m
    else
      let existing := m.getD norm []
      if existing.contains id then m else m.insert norm (existing ++ [id])
  for ref in CnLaw.Generated.ValidityEvents.knownEditions do
    registeredInstruments := registeredInstruments.insert ref.instrument
  for ver in CnLaw.Generated.EditionHistory.versions do
    registeredInstruments := registeredInstruments.insert ver.instrument
  for ver in CnLaw.Generated.ValidityEvents.nationalVersions do
    registeredInstruments := registeredInstruments.insert ver.instrument
  for st in CnLaw.Generated.ValidityEvents.checkedNationalFragments do
    registeredInstruments := registeredInstruments.insert st.id
    registeredTitles := addRegisteredTitle registeredTitles st.id st.titleZh
  for f in families do
    registeredInstruments := registeredInstruments.insert f.instrument
  for s in structures do
    registeredInstruments := registeredInstruments.insert s.reference.instrument
  for (id, title) in registeredCatalog do
    let tid := trimLawLabel id
    unless tid.isEmpty do
      registeredInstruments := registeredInstruments.insert tid
      registeredTitles := addRegisteredTitle registeredTitles tid title
  for i in [:env.header.moduleNames.size] do
    let m := env.header.moduleNames[i]!.toString
    if !ordinary m then continue
    for decl in modelTag.ext.getModuleEntries env i do
      let c ← getConstInfo decl
      let modelType ← Meta.whnf c.type
      unless modelType.isAppOf ``LegalModel do continue
      let p ← Meta.evalExpr Provision (mkConst ``Provision) (← Meta.mkAppM ``LegalModel.provision #[mkConst decl])
      let q ← Meta.evalExpr String (mkConst ``String) (← Meta.mkAppM ``LegalModel.quotation #[mkConst decl])
      let support ← Meta.evalExpr (List SourceText) (mkApp (mkConst ``List [0]) (mkConst ``SourceText))
        (← Meta.mkAppM ``LegalModel.supporting #[mkConst decl])
      let complete ← Meta.evalExpr (Option Bool) (mkApp (mkConst ``Option [0]) (mkConst ``Bool))
        (← Meta.mkAppM ``LegalModel.readingCompleteness #[mkConst decl])
      if selectedModules.contains m then
        for src in ⟨p,q⟩ :: support do
          let full := NormSemanticsPilot.verifiedCompleteSource? src structures completeSources
          match NormSemanticsPilot.quotationCoverage src full with
          | .excerpt =>
            IO.println s!"REVIEW {decl}: verified source excerpt; not complete structural-unit coverage"
          | .mismatch =>
            IO.println s!"REVIEW {decl}: quotation differs from independently pinned full source; not a semantic verdict"
          | _ => pure ()
          if let some message := itemPathMismatch src structures then
            validityIncomplete := validityIncomplete.insert m
              ((validityIncomplete.getD m #[]).push s!"{decl}: {message}")
      let related := p.law :: support.map (·.provision.law)
      for family in families do
        if selectedModules.contains family.moduleName then
          for prov in p :: support.map (·.provision) do
            if prov.law == .registered family.instrument && !family.keys.contains prov.edition then
              validityIncomplete := validityIncomplete.insert family.moduleName
                ((validityIncomplete.getD family.moduleName #[]).push
                  s!"{decl}: changed Editions owner removed or omitted a bound source edition {prov.edition}")
      for identity in editionFamilyProblems env families decl related do
        let owner := moduleOf env identity
        let message := s!"{decl}: scoped edition {identity} lacks one centralized family for its bound legal source"
        if hasRegisteredIdentity related then
          if selectedModules.contains m then
            validityIncomplete := validityIncomplete.insert m
              ((validityIncomplete.getD m #[]).push message)
          else if selectedModules.contains owner then
            validityIncomplete := validityIncomplete.insert owner
              ((validityIncomplete.getD owner #[]).push message)
        else if selectedModules.contains m then
          IO.println s!"REVIEW pending law identity: {message}"
      if selectedModules.contains m then
        let mut seenPending : Std.HashSet String := {}
        for prov in p :: support.map (·.provision) do
          if let some msg := registeredPendingDiagnostic? registeredInstruments registeredTitles prov then
            unless seenPending.contains msg do
              seenPending := seenPending.insert msg
              antiBypassIssues := antiBypassIssues.insert m ((antiBypassIssues.getD m #[]).push
                s!"{decl}: {msg}")
      if selectedModules.contains m && (p.edition.trimAscii.isEmpty || !knownEdition p || !familyEditionKnown families p || !support.all (fun s => !s.provision.edition.trimAscii.isEmpty && knownEdition s.provision && familyEditionKnown families s.provision)) then
        validityIncomplete := validityIncomplete.insert m ((validityIncomplete.getD m #[]).push
          s!"{decl}: unregistered edition for known legal source family")
      if complete == some true && validAnchor p q && support.all (fun s => validAnchor s.provision s.quotation) then
        roots := roots.push decl
      else if selectedModules.contains m then
        incomplete := incomplete.insert m ((incomplete.getD m #[]).push s!"{decl}: incomplete interpretation/source")
        let atEffectPosition := CnLaw.Generated.ValidityEvents.reviewed.any (fun row =>
          row.source.provision.law == p.law && row.source.provision.article == p.article &&
            row.source.provision.paragraph == p.paragraph)
        if validityEventTag.hasTag env decl || (atEffectPosition && (unresolvedValidity p).isNone) then
          validityIncomplete := validityIncomplete.insert m ((validityIncomplete.getD m #[]).push
            s!"{decl}: registered or marked validity model has incomplete interpretation/source")
  -- A registered effect-only authority must be modeled by the typed Directive.
  -- Matching is by reviewed legal position, not by declaration names or keywords.
  -- Ordinary legal clauses need no validity declaration; mixed clauses may have
  -- other models, but must provide the reviewed effect binding when modeled here.
  let reviewed := CnLaw.Generated.ValidityEvents.reviewed
  let mut checkedEvents : Array (String × Provision) := #[]
  let mut mixedClaims : Array (String × Provision × Name) := #[]
  for decl in roots do
    let m := moduleOf env decl
    unless selectedModules.contains m do continue
    let modelType ← Meta.whnf (← getConstInfo decl).type
    let target ← Meta.whnf modelType.getAppArgs[0]!
    let isDirective := target.isConstOf ``CnLaw.TemporalValidity.Directive
    let marked := validityEventTag.hasTag env decl
    let p ← Meta.evalExpr Provision (mkConst ``Provision)
      (← Meta.mkAppM ``LegalModel.provision #[mkConst decl])
    let q ← Meta.evalExpr String (mkConst ``String)
      (← Meta.mkAppM ``LegalModel.quotation #[mkConst decl])
    let atPosition := reviewed.filter (fun row =>
      row.source.provision.law == p.law && row.source.provision.article == p.article &&
        row.source.provision.paragraph == p.paragraph)
    let exact := atPosition.filter (fun row => row.source.provision == p)
    let pending := unresolvedValidity p
    if let some (raw, reason) := pending then
      IO.println s!"REVIEW {decl}: fixed validity quotation has unresolved metadata ({reason}); model quotation matches: {q == raw.quotation}"
    let err (message : String) := s!"{decl}: {message}"
    if !atPosition.isEmpty && exact.isEmpty && pending.isNone then
      validityIncomplete := validityIncomplete.insert m ((validityIncomplete.getD m #[]).push (err "unregistered validity edition at reviewed position"))
    else if let [row] := exact then
      if !isDirective || !marked then
        if row.effectOnly || isDirective then
          validityIncomplete := validityIncomplete.insert m ((validityIncomplete.getD m #[]).push (err "registered validity clause requires legal_validity_event and LegalModel TemporalValidity.Directive"))
        else
          mixedClaims := mixedClaims.push (m,p,decl)
      else
        let actual ← Meta.evalExpr CnLaw.TemporalValidity.Directive
          (mkConst ``CnLaw.TemporalValidity.Directive)
          (← Meta.mkAppM ``LegalModel.expected #[mkConst decl])
        -- Require the designated constructor and the generated declaration as
        -- its actual argument; merely mentioning it in a proof/dead branch is
        -- not enough. The reading source is proof-indexed by that constructor.
        let body := (← getConstInfo decl).value?.getD (mkConst ``True)
        let genArg := body.getAppArgs[1]?.bind Expr.constName?
        let usesRegistered := body.isAppOf ``LegalModel.validity &&
          (genArg.any (fun n => moduleOf env n == "CnLaw.Generated.ValidityEvents"))
        if !usesRegistered then
          validityIncomplete := validityIncomplete.insert m ((validityIncomplete.getD m #[]).push (err "validity model must use LegalModel.validity with the generated registered directive"))
        else if q != row.source.quotation || !actual.agrees row.expected then
          validityIncomplete := validityIncomplete.insert m ((validityIncomplete.getD m #[]).push (err "validity directive disagrees with registered quotation, edition, date or scope"))
        else if checkedEvents.contains (m,p) then
          validityIncomplete := validityIncomplete.insert m ((validityIncomplete.getD m #[]).push (err "duplicate validity directive for registered source"))
        else
          checkedEvents := checkedEvents.push (m,p)
    else if !exact.isEmpty then
      validityIncomplete := validityIncomplete.insert m ((validityIncomplete.getD m #[]).push (err "ambiguous validity registration"))
    else if marked || isDirective then
      if !marked || !isDirective then
        validityIncomplete := validityIncomplete.insert m ((validityIncomplete.getD m #[]).push (err "legal_validity_event requires a marked typed Directive"))
      else
        match p.law with
        | .pending _ _ => IO.println s!"REVIEW pending validity source {decl}: register before resolving an actual version"
        | .registered _ => validityIncomplete := validityIncomplete.insert m ((validityIncomplete.getD m #[]).push (err "no reviewed validity anchor; register source and effects first"))
  for (m,p,decl) in mixedClaims do
    unless checkedEvents.contains (m,p) do
      validityIncomplete := validityIncomplete.insert m ((validityIncomplete.getD m #[]).push
        s!"{decl}: mixed validity provision requires its complete legal_validity_event directive")
  -- Find source/interpretation-bound, typed adapters from local action types
  -- to the common abstraction. Merely importing Shared is not evidence.
  let mut actionAdapters : Std.HashMap Name (Array Name) := {}
  for decl in roots do
    let modelType ← Meta.whnf (← getConstInfo decl).type
    let target ← Meta.forallTelescope modelType.getAppArgs[0]! fun xs result => do
      if xs.size != 1 then return none
      let result ← Meta.whnf result
      unless result.isAppOf ``List do return none
      let element ← Meta.whnf result.getAppArgs[0]!
      unless element.isConstOf ``CnLaw.Semantics.Shared.ActionVocabulary.Action do return none
      let type ← Meta.whnf (← Meta.inferType xs[0]!)
      return type.constName?
    if let some n := target then
      if actionTypeTag.hasTag env n && moduleOf env n == moduleOf env decl then
        actionAdapters := actionAdapters.insert n ((actionAdapters.getD n #[]).push decl)
  -- A proof-indexed mapping must name the exact list-valued LegalModel in the
  -- same topic module. Neither a second interpretation nor a nonempty table for
  -- some unrelated list can satisfy this requirement.
  let mut mapped : Std.HashSet Name := {}
  let mut mappedConstructors : Std.HashSet Name := {}
  for i in [:env.header.moduleNames.size] do
    let m := env.header.moduleNames[i]!.toString
    if !ordinary m then continue
    for decl in modelTag.ext.getModuleEntries env i do
      let c ← getConstInfo decl
      let mappingType ← Meta.whnf c.type
      if mappingType.isAppOf ``LegalModel.EnumerationProjection then
        if selectedModules.contains m then
          incomplete := incomplete.insert m ((incomplete.getD m #[]).push
            s!"{decl}: review projection must use norm_projection, not legal_model")
        continue
      unless mappingType.isAppOf ``LegalModel.EnumerationMapping do continue
      let target := mappingType.getAppArgs.back?.bind Expr.constName?
      if let some n := target then
        if roots.contains n && moduleOf env n == m then
          let termsPresent ← Meta.evalExpr Bool (mkConst ``Bool)
            (← Meta.mkAppM ``LegalModel.EnumerationMapping.sourceTermsPresent #[mkConst decl])
          if termsPresent then
            mapped := mapped.insert n
            roots := roots.push decl
            if selectedModules.contains m then
              let values ← listConstructorValues (← Meta.mkAppM ``LegalModel.expected #[mkConst n])
              for (c, value) in values do
                mappedConstructors := mappedConstructors.insert c
                let ctor ← getConstInfoCtor c
                if actionTypeTag.hasTag env ctor.induct then
                  if let #[adapter] := actionAdapters.getD ctor.induct #[] then
                    let ap ← Meta.evalExpr Provision (mkConst ``Provision)
                      (← Meta.mkAppM ``LegalModel.provision #[mkConst adapter])
                    let aq ← Meta.evalExpr String (mkConst ``String)
                      (← Meta.mkAppM ``LegalModel.quotation #[mkConst adapter])
                    let support ← Meta.evalExpr (List SourceText) (mkApp (mkConst ``List [0]) (mkConst ``SourceText))
                      (← Meta.mkAppM ``LegalModel.supporting #[mkConst adapter])
                    let p ← Meta.evalExpr Provision (mkConst ``Provision)
                      (← Meta.mkAppM ``LegalModel.provision #[mkConst n])
                    let q ← Meta.evalExpr String (mkConst ``String)
                      (← Meta.mkAppM ``LegalModel.quotation #[mkConst n])
                    unless (⟨ap, aq⟩ :: support).contains (⟨p, q⟩ : SourceText) do
                      incomplete := incomplete.insert m ((incomplete.getD m #[]).push
                        s!"{decl}: shared action adapter {adapter} lacks exact source for {n}")
                    let f ← Meta.mkAppM ``LegalModel.expected #[mkConst adapter]
                    let sharedType := mkApp (mkConst ``List [0]) (mkConst ``CnLaw.Semantics.Shared.ActionVocabulary.Action)
                    let shared ← Meta.evalExpr (List CnLaw.Semantics.Shared.ActionVocabulary.Action) sharedType (mkApp f value)
                    if shared.isEmpty then
                      incomplete := incomplete.insert m ((incomplete.getD m #[]).push s!"{decl}: unmapped shared action value {c}")
                  else
                    incomplete := incomplete.insert m ((incomplete.getD m #[]).push s!"{decl}: action value {c} has no unique source-bound Shared action adapter")
          else if selectedModules.contains m then
            incomplete := incomplete.insert m ((incomplete.getD m #[]).push s!"{decl}: canonical terms missing from model quotation")
        else if selectedModules.contains m then
          incomplete := incomplete.insert m ((incomplete.getD m #[]).push s!"{decl}: enumeration mapping must reference a complete model in the same topic")
  -- Independent review descriptors have their own classification, and their
  -- dependent target must be the exact complete legal model in the same topic.
  for i in [:env.header.moduleNames.size] do
    let m := env.header.moduleNames[i]!.toString
    if !ordinary m then continue
    for decl in projectionTag.ext.getModuleEntries env i do
      let ty ← Meta.whnf (← getConstInfo decl).type
      if ty.isConstOf ``LegalModel.HistoricalQuotationProjection then
        if selectedModules.contains m then
          let declared ← Meta.evalExpr (List SourceText)
            (mkApp (mkConst ``List [0]) (mkConst ``SourceText))
            (← Meta.mkAppM ``LegalModel.HistoricalQuotationProjection.sources #[mkConst decl])
          let mut bound : List SourceText := []
          for n in roots do
            if moduleOf env n == m && (← Meta.whnf (← getConstInfo n).type).isAppOf ``LegalModel then
              let p ← Meta.evalExpr Provision (mkConst ``Provision)
                (← Meta.mkAppM ``LegalModel.provision #[mkConst n])
              let q ← Meta.evalExpr String (mkConst ``String)
                (← Meta.mkAppM ``LegalModel.quotation #[mkConst n])
              let s ← Meta.evalExpr (List SourceText) (mkApp (mkConst ``List [0]) (mkConst ``SourceText))
                (← Meta.mkAppM ``LegalModel.supporting #[mkConst n])
              bound := ⟨p,q⟩ :: s ++ bound
          unless !declared.isEmpty && declared.all bound.contains do
            incomplete := incomplete.insert m ((incomplete.getD m #[]).push
              s!"{decl}: historical projection must use exact sources of complete local models")
        continue
      unless ty.isAppOf ``LegalModel.EnumerationProjection do
        if selectedModules.contains m then
          incomplete := incomplete.insert m ((incomplete.getD m #[]).push
            s!"{decl}: norm_projection requires an EnumerationProjection")
        continue
      if let some n := ty.getAppArgs.back?.bind Expr.constName? then
        if roots.contains n && moduleOf env n == m then
          -- Validate association but never mark arbitrary test dependencies as
          -- source-bound normative models.
          continue
      if selectedModules.contains m then
        incomplete := incomplete.insert m ((incomplete.getD m #[]).push
          s!"{decl}: review projection must name a complete model in the same topic")
  -- Identity maps are proof-indexed by the exact bound organization model;
  -- a second spelling, an unbound ID, or a raw literal in a consumer is not a
  -- substitute for importing the owning definition. Identity is not authorization.
  let mut organizationModels : Std.HashSet Name := {}
  let mut organizationDefinitions : Std.HashSet Name := {}
  let mut organizationKeys : Std.HashMap (Name × String) (Name × Name) := {}
  let mut organizationNames : Std.HashMap String (Array (CnLaw.Organization.OrgRef × Name)) := {}
  let mut distinctions : List (CnLaw.Organization.OrgId × CnLaw.Organization.OrgId) := []
  let mut organizationUses : Std.HashMap Name (Array Name) := {}
  for i in [:env.header.moduleNames.size] do
    let m := env.header.moduleNames[i]!.toString
    if !ordinary m then continue
    for decl in organizationDistinctionTag.ext.getModuleEntries env i do
      let ty ← Meta.whnf (← getConstInfo decl).type
      if let some target := ty.getAppArgs.back?.bind Expr.constName? then
        if roots.contains target && moduleOf env target == m then
          let pair ← Meta.evalExpr (CnLaw.Organization.OrgId × CnLaw.Organization.OrgId)
            (mkApp2 (mkConst ``Prod [0,0]) (mkConst ``CnLaw.Organization.OrgId) (mkConst ``CnLaw.Organization.OrgId))
            (← Meta.mkAppM ``LegalModel.expected #[mkConst target])
          distinctions := pair :: distinctions
          roots := roots.push decl
          continue
      if selectedModules.contains m then
        newOrganizationIssues := newOrganizationIssues.insert m ((newOrganizationIssues.getD m #[]).push
          s!"{decl}: organization distinction requires a complete source-bound identity distinction")
    for decl in organizationUseTag.ext.getModuleEntries env i do
      let ty ← Meta.whnf (← getConstInfo decl).type
      if let some mapping := ty.getAppArgs.back?.bind Expr.constName? then
        if roots.contains mapping && moduleOf env mapping == m then
          organizationUses := organizationUses.insert mapping ((organizationUses.getD mapping #[]).push decl)
          roots := roots.push decl
          continue
      if selectedModules.contains m then
        newOrganizationIssues := newOrganizationIssues.insert m ((newOrganizationIssues.getD m #[]).push
          s!"{decl}: organization use must reference a complete local EnumerationMapping")
  for i in [:env.header.moduleNames.size] do
    let m := env.header.moduleNames[i]!.toString
    if !ordinary m then continue
    for decl in organizationTag.ext.getModuleEntries env i do
      let mappingType ← Meta.whnf (← getConstInfo decl).type
      let target := mappingType.getAppArgs.back?.bind Expr.constName?
      let category := mappingType.getAppArgs[0]?.bind Expr.constName?
      if let some n := target then
        if let some kind := category then
          if roots.contains n && moduleOf env n == m &&
             (kind == ``CnLaw.Organization.OrgId || kind == ``CnLaw.Organization.OrgType) then
            let termsPresent ← Meta.evalExpr Bool (mkConst ``Bool)
              (← Meta.mkAppM ``CnLaw.Organization.IdentityNames.sourceTermsPresent #[mkConst decl])
            if termsPresent then
              let expected ← Meta.mkAppM ``LegalModel.expected #[mkConst n]
              let key ← Meta.evalExpr String (mkConst ``String)
                (← Meta.mkAppM (if kind == ``CnLaw.Organization.OrgId then
                  ``CnLaw.Organization.OrgId.key else ``CnLaw.Organization.OrgType.key) #[expected])
              let defs ← organizationOrigins kind n
              let owner := defs.head?.getD n
              let previous := organizationKeys.get? (kind,key)
              let conflict := previous.any (fun entry => entry.1 != owner)
              if conflict then
                if let some (otherOwner, otherMapping) := previous then
                  let otherModule := moduleOf env otherMapping
                  let message := s!"{decl}: duplicate organization key {key} with {otherMapping}; reuse {otherOwner}"
                  for affected in [m, otherModule].eraseDups do
                    if selectedModules.contains affected then
                      newOrganizationIssues := newOrganizationIssues.insert affected
                        ((newOrganizationIssues.getD affected #[]).push message)
              if !key.isEmpty && defs.length == 1 && !conflict then
                organizationKeys := organizationKeys.insert (kind,key) (owner,decl)
                organizationModels := organizationModels.insert n
                organizationDefinitions := organizationDefinitions.insert owner
                let names ← Meta.evalExpr (List String)
                  (mkApp (mkConst ``List [0]) (mkConst ``String))
                  (← Meta.mkAppM ``CnLaw.Organization.IdentityNames.names #[mkConst decl])
                let ref : CnLaw.Organization.OrgRef :=
                  if kind == ``CnLaw.Organization.OrgId then .organization ⟨key⟩ else .organizationType ⟨key⟩
                for name in names do
                  let previousNames := organizationNames.getD name #[]
                  if let .organization current := ref then
                    for (prior, oldDecl) in previousNames do
                      if let .organization other := prior then
                        if other != current && !distinctions.contains (other,current) && !distinctions.contains (current,other) then
                          let message := s!"{decl}: registered organization name {name} already identifies {oldDecl}; reuse the definition or bind distinct identity evidence"
                          for affected in [m, moduleOf env oldDecl].eraseDups do
                            if selectedModules.contains affected then
                              newOrganizationIssues := newOrganizationIssues.insert affected
                                ((newOrganizationIssues.getD affected #[]).push message)
                  organizationNames := organizationNames.insert name (previousNames.push (ref,decl))
                roots := roots.push decl
                continue
      if selectedModules.contains m then
        newOrganizationIssues := newOrganizationIssues.insert m ((newOrganizationIssues.getD m #[]).push
          s!"{decl}: organization mapping requires one source-bound identity and nonconflicting canonical name evidence")
  -- When a reviewed mapping explicitly uses the exact registered organization
  -- label, its typed meaning must reference the defined organ/category. A local
  -- enum is permitted, but it must project to the common organization reference.
  -- Other words are not guessed to be legal organization names.
  for i in [:env.header.moduleNames.size] do
    let m := env.header.moduleNames[i]!.toString
    unless selectedModules.contains m do continue
    for decl in modelTag.ext.getModuleEntries env i do
      let ty ← Meta.whnf (← getConstInfo decl).type
      unless ty.isAppOf ``LegalModel.EnumerationMapping do continue
      unless roots.contains decl do continue
      let entries ← enumerationEntries (← Meta.mkAppM ``LegalModel.EnumerationMapping.entries #[mkConst decl])
      for (term, values) in entries do
        let name ← Meta.evalExpr String (mkConst ``String) term
        let known := (organizationNames.getD name #[]).map Prod.fst
        if known.isEmpty then continue
        let α ← Meta.whnf ty.getAppArgs[0]!
        for value in ← listValues values do
          let resolved ← if α.isConstOf ``CnLaw.Organization.OrgId then do
              pure (some (.organization (← Meta.evalExpr CnLaw.Organization.OrgId (mkConst ``CnLaw.Organization.OrgId) value)))
            else if α.isConstOf ``CnLaw.Organization.OrgType then do
              pure (some (.organizationType (← Meta.evalExpr CnLaw.Organization.OrgType (mkConst ``CnLaw.Organization.OrgType) value)))
            else if α.isConstOf ``CnLaw.Organization.OrgRef then do
              pure (some (← Meta.evalExpr CnLaw.Organization.OrgRef (mkConst ``CnLaw.Organization.OrgRef) value))
            else if let #[adapter] := organizationUses.getD decl #[] then
              let ref ← Meta.mkAppM ``CnLaw.Organization.OrganizationReferences.referent #[mkConst adapter, value]
              Meta.evalExpr (Option CnLaw.Organization.OrgRef)
                (mkApp (mkConst ``Option [0]) (mkConst ``CnLaw.Organization.OrgRef)) ref
            else pure none
          if !(resolved.any known.contains) then
            newOrganizationIssues := newOrganizationIssues.insert m ((newOrganizationIssues.getD m #[]).push
              s!"{decl}: mapped organization name {name} requires a source-bound legal_organization_use reference to the registered definition")
  for decl in roots do
    let c ← getConstInfo decl
    let m := moduleOf env decl
    let modelType ← Meta.whnf c.type
    if selectedModules.contains m && modelType.isAppOf ``LegalModel then
      let meaningType ← Meta.whnf modelType.getAppArgs[0]!
      if (meaningType.isConstOf ``CnLaw.Organization.OrgId ||
          meaningType.isConstOf ``CnLaw.Organization.OrgType) && !organizationModels.contains decl then
        newOrganizationIssues := newOrganizationIssues.insert m ((newOrganizationIssues.getD m #[]).push
          s!"{decl}: missing source-bound legal_organization name mapping")
      if meaningType.isAppOf ``List && !mapped.contains decl then
        incomplete := incomplete.insert m ((incomplete.getD m #[]).push s!"{decl}: missing complete EnumerationMapping")
  let covered := dependencies env roots
  let judgmentCovered ← meaningDependencies env roots
  let mut rootModules : Std.HashSet String := {}
  for root in roots do
    rootModules := rootModules.insert (moduleOf env root)
  let mut byModule : Std.HashMap String (Array (Name × ConstantInfo)) := {}
  let mut sourceUsers : Std.HashMap Name (Array Name) := {}
  let mut directRuleCompDefs : Std.HashSet Name := {}
  let mut metadataOwners := families.map (fun f => (f.instrument, f.moduleName))
  -- Keep the original fold order, filtering before allocating pairs or
  -- rendering a module name for every constant in Lean and its imports.
  let relevant := env.header.moduleNames.map fun name =>
    let m := name.toString
    if ordinary m || selectedModules.contains m then some m else none
  let constants := env.constants.fold (init := []) fun rows n c =>
    let m := match env.getModuleIdxFor? n with
      | some i => relevant[i]!
      | none => if selectedModules.contains "" then some "" else none
    match m with
      | some m => (m, n, c) :: rows
      | none => rows
  for (m, n, c) in constants do
    if selectedModules.contains m then
      byModule := byModule.insert m ((byModule.getD m #[]).push (n, c))
    if ordinary m then
      if let .defnInfo info := c then
        let defRefs := info.type.getUsedConstants ++ info.value.getUsedConstants
        if defRefs.contains ``CnLaw.Interpretation.DisagreeOn ||
            defRefs.contains ``CnLaw.Interpretation.EquivalentOn then
          directRuleCompDefs := directRuleCompDefs.insert n
      if (← findDeclarationRangesCore? n).isSome then
        for dep in (c.type.getUsedConstants ++ (c.value?.map (·.getUsedConstants) |>.getD #[])).toList.eraseDups do
          if sourceTag.hasTag env dep && n != dep then
            sourceUsers := sourceUsers.insert dep ((sourceUsers.getD dep #[]).push n)
      if let some body := c.value? then
        -- A mere alias of an imported version is not a second owner. A direct
        -- constructor has an independently maintained instrument identity.
        if c.type.isConstOf ``CnLaw.Edition.Version && body.isAppOf ``CnLaw.Edition.Version.mk then
          let instrument ← Meta.evalExpr String (mkConst ``String)
            (← Meta.mkAppM ``CnLaw.Edition.Version.instrument #[mkConst n])
          unless metadataOwners.contains (instrument, m) do
            metadataOwners := metadataOwners.push (instrument, m)
        else if c.type.isConstOf ``CnLaw.Edition.Reference && body.isAppOf ``CnLaw.Edition.Reference.mk then
          let instrument ← Meta.evalExpr String (mkConst ``String)
            (← Meta.mkAppM ``CnLaw.Edition.Reference.instrument #[mkConst n])
          unless metadataOwners.contains (instrument, m) do
            metadataOwners := metadataOwners.push (instrument, m)
  for (law, owner) in metadataOwners do
    if selectedModules.contains owner && metadataOwners.any (fun other => other.1 == law && other.2 != owner) then
      validityIncomplete := validityIncomplete.insert owner
        ((validityIncomplete.getD owner #[]).push
          s!"{owner}: multiple edition owners for instrument {law}")
  -- Index the same rendered names used by the driver once per audit.
  let mut moduleIndex : Std.HashMap String (Array Name) := {}
  for name in env.header.moduleNames do
    let key := name.toString
    if selectedModules.contains key then
      moduleIndex := moduleIndex.insert key ((moduleIndex.getD key #[]).push name)
  for m in modules do
    let before := errors.size
    errors := errors ++ incomplete.getD m #[]
    let independent := validityIncomplete.getD m #[]
    strictErrors := strictErrors ++ independent
    errors := errors ++ independent
    let orgIssues := newOrganizationIssues.getD m #[]
    if newGateAdvisory then
      for issue in orgIssues do IO.println s!"REVIEW transition #2074: {issue}"
    else
      strictErrors := strictErrors ++ orgIssues
      errors := errors ++ orgIssues
    let antiBypass := antiBypassIssues.getD m #[]
    if antiBypassAdvisory then
      for issue in antiBypass do IO.println s!"REVIEW transition #2348: {issue}"
    else
      errors := errors ++ antiBypass
    -- Follow the actual per-module import DAG, not the union across unrelated
    -- modules in a full inventory.
    let mut imports := moduleIndex.getD m #[]
    if let some idx := imports[0]?.bind env.getModuleIdx? then
      for imp in env.header.moduleData[idx]!.imports do
        if let some depIdx := env.getModuleIdx? imp.module then
          if (env.getDeprecatedModuleByIdx? depIdx).isSome then
            let message := s!"{m}: direct import of deprecated module {imp.module}"
            strictErrors := strictErrors.push message
            errors := errors.push message

    let mut visited : Std.HashSet Name := {}
    let mut j := 0
    while j < imports.size do
      let dep := imports[j]!
      j := j + 1
      if visited.contains dep then continue
      visited := visited.insert dep
      let s := dep.toString
      if s == "CnLawNational" || s.startsWith "CnLawNational." ||
         s == "CnLawNormVerify" || s.startsWith "CnLawNormVerify." ||
         (s.startsWith "CnLaw.Generated." && s.endsWith ".NormVerify") then
        errors := errors.push s!"{m}: forbidden dependency: {s}"
      if let some idx := env.getModuleIdx? dep then
        imports := imports ++ (env.header.moduleData[idx]!.imports.map (·.module))

    let src ← IO.FS.readFile (sourceRoot ++ "/" ++ m.replace "." "/" ++ ".lean")
    let fmap := src.toFileMap
    for (n, c) in byModule.getD m #[] do
      unless (match c with | .defnInfo _ | .inductInfo _ | .opaqueInfo _ | .thmInfo _ => true | _ => false) do continue
      if env.isProjectionFn n then continue
      let some r ← findDeclarationRangesCore? n | continue
      let selected := String.Pos.Raw.extract src (fmap.ofPosition r.selectionRange.pos) (fmap.ofPosition r.selectionRange.endPos)
      -- The compiler supplies the original identifier range; generated deriving
      -- declarations have a different name from that range. Strip guillemets on
      -- both sides so French-quoted declarations (including names with spaces)
      -- cannot bypass the audit loop.
      let legacyAuthored := n.toString == selected || n.toString.endsWith ("." ++ selected)
      let cleanName := ((privateToUserName n).toString.replace "«" "").replace "»" ""
      let absolute := selected.startsWith "_root_."
      let cleanSelected := ((selected.dropPrefix "_root_.").toString.replace "«" "").replace "»" ""
      let authored := cleanName == cleanSelected || (!absolute && cleanName.endsWith ("." ++ cleanSelected))
      unless authored do continue
      if antiBypassAdvisory && !legacyAuthored then
        IO.println s!"REVIEW transition #2348: {n}: guillemet- or _root_-qualified declaration enters strict conformance audit after transition window"
        continue
      let refs := c.type.getUsedConstants ++ (c.value?.map (·.getUsedConstants) |>.getD #[])
      -- Detect the actual typed constructor, not arbitrary numeric tuples.
      -- The legacy pair remains compilable for frozen models.
      if refs.contains ``ArticleId.mk then
        let message := s!"{n}: use ArticleId.ordinary, .inserted or .dotted (or the ordinary numeral shorthand), not the legacy pair constructor"
        strictErrors := strictErrors.push message
        errors := errors.push message
      for dep in refs do
        if sourceTag.hasTag env dep && ordinary (moduleOf env dep) && moduleOf env dep != m then
          let message := s!"{n}: cross-file legal_source reference {dep}; cite its law source locally or reuse the bound model"
          strictErrors := strictErrors.push message
          errors := errors.push message
        if Lean.Linter.isDeprecated env dep then
          let message := s!"{n}: uses deprecated declaration {dep}"
          strictErrors := strictErrors.push message
          errors := errors.push message

      let orgRaw := refs.contains ``CnLaw.Organization.OrgId.mk ||
        refs.contains ``CnLaw.Organization.OrgType.mk
      if orgRaw && !organizationDefinitions.contains n && !organizationModels.contains n then
        let message := s!"{n}: raw organization identity/category construction requires its source-bound legal_organization owner"
        if newGateAdvisory then IO.println s!"REVIEW transition #2074: {message}"
        else
          errors := errors.push message
          strictErrors := strictErrors.push message
      for dep in refs do
        if dep != n && ordinary (moduleOf env dep) then
          if let some info := env.find? dep then
            if (info.type.isConstOf ``CnLaw.Organization.OrgId || info.type.isConstOf ``CnLaw.Organization.OrgType) &&
                !organizationDefinitions.contains dep then
              let kind := info.type.constName?.getD ``CnLaw.Organization.OrgId
              let origins ← organizationOrigins kind dep
              unless match origins with | [owner] => organizationDefinitions.contains owner | _ => false do
                let message := s!"{n}: organization reference {dep} lacks a source-bound legal_organization owner"
                if newGateAdvisory then IO.println s!"REVIEW transition #2074: {message}"
                else
                  errors := errors.push message
                  strictErrors := strictErrors.push message
      -- Public proof statements must depend on an actual bound legal model;
      -- proof-body references alone do not justify a new normative assertion.
      let moduleHasRoots := rootModules.contains m
      if let .thmInfo _ := c then
        if mayMentionRuleComparison env directRuleCompDefs c.type then
          for issue in ← decoupledRuleComparisonSides env covered directRuleCompDefs moduleHasRoots #[] true {} c.type do
            if antiBypassAdvisory then
              IO.println s!"REVIEW transition #2348: {n}: {issue}"
            else
              errors := errors.push s!"{n}: {issue}"
        if let some reason := auxiliaryTag.getParam? env n then
          let expandedConsts ← collectExpandedConstants env c.type
          if expandedConsts.toList.any (fun d =>
              covered.contains d && modelTag.hasTag env d && isDefnInfo env d) then
            let message := s!"{n}: theorem referencing a bound legal_model definition cannot be classified as legal_auxiliary (remove @[legal_auxiliary])"
            if antiBypassAdvisory then
              IO.println s!"REVIEW transition #2348: {message}"
            else
              errors := errors.push message
          else
            IO.println s!"REVIEW auxiliary theorem {n}: {reason}"
        else if !(c.type.getUsedConstants.any (fun d =>
            (covered.contains d && modelTag.hasTag env d) ||
            (match env.find? d with
             | some (.ctorInfo ctor) => covered.contains ctor.induct && modelTag.hasTag env ctor.induct
             | _ => false))) then
          errors := errors.push s!"{n}: theorem statement has no bound legal model (classify a pure helper or bind its legal judgment)"
        continue
      if let .defnInfo info := c then
        let returnsProp ← Meta.forallTelescope info.type fun _ ret => return (← Meta.whnf ret).isProp
        if returnsProp && mayMentionRuleComparison env directRuleCompDefs info.value then
          for issue in ← decoupledRuleComparisonSides env covered directRuleCompDefs moduleHasRoots #[] true {} info.value do
            if antiBypassAdvisory then
              IO.println s!"REVIEW transition #2348: {n}: {issue}"
            else
              errors := errors.push s!"{n}: {issue}"
      let model := modelTag.hasTag env n
      let source := sourceTag.hasTag env n
      let auxiliary := (auxiliaryTag.getParam? env n).isSome || editionSelectionTag.hasTag env n
      let projection := projectionTag.hasTag env n
      let editionFamily := editionFamilyTag.hasTag env n
      let editionIdentity := families.any (fun f => f.identityType == n && f.moduleName == m)
      let versionMetadata := editionFamily || editionIdentity
      -- An already registered family is the source of identity, not repeated
      -- literals in a topic. Inspect the authored body without unfolding helpers.
      let owningModule := families.any (fun f => f.moduleName == m)
      let isDirectMetadata := c.type.isConstOf ``CnLaw.Edition.Reference ||
        c.type.isConstOf ``CnLaw.Edition.Version
      unless editionFamily do
        let literals ← match c.value? with
          | some body => literalSourceIdentities body
          | none => pure []
        for law in literals.eraseDups do
          if families.any (·.instrument == law) &&
              !(isDirectMetadata && families.any (fun f => f.instrument == law && f.moduleName == m)) then
            let message := s!"{n}: use the centralized edition family instead of a literal source identity ({law})"
            strictErrors := strictErrors.push message
            errors := errors.push message
      -- Check direct typed sources independently of old classification debt.
      let directType ← Meta.whnf c.type
      if directType.isAppOf ``CnLaw.Edition.Family && !editionFamilyTag.hasTag env n then
        let message := s!"{n}: direct Edition.Family must be marked legal_edition_family"
        strictErrors := strictErrors.push message
        errors := errors.push message
      if model && !versionedModelTag.hasTag env n then
        let inputs := (← crossVersionInputs families c.type).eraseDups
        unless inputs.isEmpty do
          let deps := dependencies env #[n]
          for identity in inputs do
            let mut bound := false
            for dep in deps.toList do
              if versionedModelTag.hasTag env dep then
                if let some info := env.find? dep then
                  let ty ← Meta.whnf info.type
                  if ty.isAppOf ``LegalModel.Versioned &&
                      ty.getAppArgs[0]?.bind Expr.constName? == some identity then
                    bound := true
            unless bound && usesVersionedDispatch env n do
              let message := s!"{n}: cross-version legal model input {identity} requires a legal_versioned_model binding"
              strictErrors := strictErrors.push message
              errors := errors.push message
      if directType.isAppOf ``LegalModel.Versioned then
        if let some body := c.value? then
          for (firstCase,secondCase,sameReading) in ← redundantVersionCases body do
            if sameReading then
              let message := s!"{n}: versioned cases {firstCase+1} and {secondCase+1} duplicate the same source, parameters and reading; use one retained case"
              if newGateAdvisory then IO.println s!"REVIEW transition #2074: {message}"
              else
                errors := errors.push message
                strictErrors := strictErrors.push message
            else
              IO.println s!"REVIEW {n}: versioned cases {firstCase+1} and {secondCase+1} have equal text and parameters but different readings; check whether separate cases are justified"
        unless model && versionedModelTag.hasTag env n && !auxiliary do
          let message := s!"{n}: use legal_versioned_model for the complete versioned declaration"
          strictErrors := strictErrors.push message
          errors := errors.push message
        let evidence ← Meta.evalExpr Bool (mkConst ``Bool)
          (← Meta.mkAppM ``LegalModel.Versioned.exactLineageValid #[mkConst n])
        unless evidence do
          let message := s!"{n}: versioned model lineage does not connect exact primary/related source quotations"
          strictErrors := strictErrors.push message
          errors := errors.push message
        let count ← Meta.evalExpr Nat (mkConst ``Nat)
          (← Meta.mkAppM ``LegalModel.Versioned.ruleCount #[mkConst n])
        let mut exposed : List Nat := []
        let mut exposedCases : Array Name := #[]
        for (caseName, caseInfo) in byModule.getD m #[] do
          if modelTag.hasTag env caseName then
            if let some body := caseInfo.value? then
              if body.isAppOf ``LegalModel.Versioned.caseAt then
                let args := body.getAppArgs
                if args[3]?.bind Expr.constName? == some n then
                  if let some index := args[4]? then
                    let i ← Meta.evalExpr Nat (mkConst ``Nat) index
                    exposed := i :: exposed
                    exposedCases := exposedCases.push caseName
        if exposed.length != count || !(List.range count).all exposed.contains then
          let message := s!"{n}: every versioned model case requires one automatically discoverable direct projection"
          strictErrors := strictErrors.push message
          errors := errors.push message
        -- Once an author registers a shared terminology mapping, each case
        -- must actually have a mapping. A changed source/meaning is not
        -- silently omitted; the author supplies a separate template.
        if (byModule.getD m #[]).any (fun (decl,_) =>
            versionedMappingTag.getParam? env decl == some n) then
          for caseName in exposedCases do
            let mut hasMapping := false
            for (candidate,info) in byModule.getD m #[] do
              if modelTag.hasTag env candidate then
                let ty ← Meta.whnf info.type
                if ty.isAppOf ``LegalModel.EnumerationMapping &&
                    ty.getAppArgs.back?.bind Expr.constName? == some caseName then
                  hasMapping := true
            unless hasMapping do
              let message := s!"{n}: versioned mapping is missing for changed or unmatched case {caseName}; declare a source-specific mapping"
              if newGateAdvisory then IO.println s!"REVIEW transition #2074: {message}"
              else
                errors := errors.push message
                strictErrors := strictErrors.push message
        let lineage ← Meta.evalExpr (List ReviewedProvisionChange)
          (mkApp (mkConst ``List [0]) (mkConst ``ReviewedProvisionChange))
          (← Meta.mkAppM ``LegalModel.Versioned.lineage #[mkConst n])
        -- A typed change proves well-formed endpoints, but only independently
        -- registered exact evidence is accepted as confirmed provision lineage.
        if !lineage.all (fun row =>
            CnLaw.Generated.EditionHistory.reviewedChanges.any row.sameRegistration) then
          let message := s!"{n}: versioned model lineage requires registered exact provision change evidence"
          strictErrors := strictErrors.push message
          errors := errors.push message
      if directType.isConstOf ``SourceText then
        let s ← Meta.evalExpr SourceText (mkConst ``SourceText) (mkConst n)
        if let some msg := registeredPendingDiagnostic? registeredInstruments registeredTitles s.provision then
          if antiBypassAdvisory then
            IO.println s!"REVIEW transition #2348: {n}: {msg}"
          else
            errors := errors.push s!"{n}: {msg}"
        if let some message := itemPathMismatch s structures then
          let issue := s!"{n}: {message}"
          strictErrors := strictErrors.push issue
          errors := errors.push issue
        if s.provision.edition.trimAscii.isEmpty || !knownEdition s.provision || !familyEditionKnown families s.provision then
          let message := s!"{n}: missing or unregistered explicit edition"
          strictErrors := strictErrors.push message
          errors := errors.push message
      -- An unclassified direct model must not bypass new validity checks
      -- during the old architecture advisory transition.
      if !model && directType.isAppOf ``LegalModel then
        let p ← Meta.evalExpr Provision (mkConst ``Provision)
          (← Meta.mkAppM ``LegalModel.provision #[mkConst n])
        let support ← Meta.evalExpr (List SourceText) (mkApp (mkConst ``List [0]) (mkConst ``SourceText))
          (← Meta.mkAppM ``LegalModel.supporting #[mkConst n])
        let mut seenPending : Std.HashSet String := {}
        for prov in p :: support.map (·.provision) do
          if let some msg := registeredPendingDiagnostic? registeredInstruments registeredTitles prov then
            unless seenPending.contains msg do
              seenPending := seenPending.insert msg
              if antiBypassAdvisory then
                IO.println s!"REVIEW transition #2348: {n}: {msg}"
              else
                errors := errors.push s!"{n}: {msg}"
        let meaning ← Meta.whnf directType.getAppArgs[0]!
        let related := p.law :: support.map (·.provision.law)
        for identity in editionFamilyProblems env families n related do
          let message := s!"{n}: scoped edition {identity} lacks one centralized family for its bound legal source"
          if hasRegisteredIdentity related then
            strictErrors := strictErrors.push message
            errors := errors.push message
          else IO.println s!"REVIEW pending law identity: {message}"
        let atPosition := reviewed.any (fun row =>
          row.source.provision.law == p.law && row.source.provision.article == p.article &&
            row.source.provision.paragraph == p.paragraph)
        if (atPosition && (unresolvedValidity p).isNone) || meaning.isConstOf ``CnLaw.TemporalValidity.Directive ||
            p.edition.trimAscii.isEmpty || !knownEdition p || !familyEditionKnown families p ||
            !support.all (fun s => !s.provision.edition.trimAscii.isEmpty && knownEdition s.provision && familyEditionKnown families s.provision) then
          let message := s!"{n}: unclassified direct legal model at reviewed validity position or with invalid edition"
          strictErrors := strictErrors.push message
          errors := errors.push message
      if validityEventTag.hasTag env n then
        let directType ← Meta.whnf c.type
        let valid ← if directType.isAppOf ``LegalModel then do
          let meaning ← Meta.whnf directType.getAppArgs[0]!
          pure (meaning.isConstOf ``CnLaw.TemporalValidity.Directive)
        else pure false
        unless model && valid do
          let message := s!"{n}: legal_validity_event requires a directly marked LegalModel TemporalValidity.Directive"
          strictErrors := strictErrors.push message
          errors := errors.push message
      -- A provision-change binding must use the actual checked event group.
      -- It is independent of whole-law validity and old classification debt.
      let isChange ← if directType.isAppOf ``LegalModel then do
        let meaning ← Meta.whnf directType.getAppArgs[0]!
        pure (meaning.isConstOf ``CnLaw.Edition.Change)
      else pure false
      let changeMarked := provisionChangeTag.hasTag env n
      if isChange || changeMarked then
        if m.endsWith ".Editions" then
          let message := s!"{n}: provision change belongs in its topic, not the common Editions module"
          strictErrors := strictErrors.push message
          errors := errors.push message
        let body := c.value?.getD (mkConst ``True)
        let registration := body.getAppArgs[0]?.bind Expr.constName?
        let bound := body.isAppOf ``LegalModel.provisionChange &&
          registration.any (fun d => moduleOf env d == "CnLaw.Generated.EditionHistory")
        unless isChange && changeMarked && model && bound && roots.contains n do
          let message := s!"{n}: provision change requires a complete marked LegalModel using the generated registered change"
          strictErrors := strictErrors.push message
          errors := errors.push message
      let result ← Meta.forallTelescope c.type fun _ t => Meta.whnf t
      -- Constructing edition metadata belongs to the central owner; using a
      -- supplied version in calendar/transition rules is not restricted.
      let resultRefs := result.getUsedConstants
      let bodyRefs := c.value?.map (·.getUsedConstants) |>.getD #[]
      if !(owningModule || m.endsWith ".Editions") &&
          ((resultRefs.contains ``CnLaw.Edition.Version && bodyRefs.contains ``CnLaw.Edition.Version.mk) ||
           (resultRefs.contains ``CnLaw.Edition.Reference && bodyRefs.contains ``CnLaw.Edition.Reference.mk)) then
        let message := s!"{n}: construct edition identities or windows in the owning module"
        strictErrors := strictErrors.push message
        errors := errors.push message
      if result.isAppOf ``Option then
        if let some t := result.getAppArgs[0]?.bind Expr.constName? then
          if moduleOf env t == m && !(← enumerationConstructors t).isEmpty &&
              !(families.any (·.identityType == t)) then
            IO.println s!"REVIEW {n}: local finite selection result {t}; if it represents legal editions, associate a central family (not inferred)"
      let reading := result.isAppOf ``Interpretation.Reading
      let preExistingIncompatible :=
        (versionMetadata && (model || source || auxiliary || projection)) ||
        (!model && (actionTypeTag.hasTag env n || nonActionTypeTag.hasTag env n || validityEventTag.hasTag env n)) ||
        (model && (source || auxiliary || projection)) || (source && (auxiliary || projection)) ||
        (auxiliary && (projection || reading || result.isAppOf ``LegalModel ||
          result.isAppOf ``LegalModel.EnumerationProjection || result.isConstOf ``SourceText))
      let newAuxIncompatible := auxiliary && (
        result.isAppOf ``LegalModel.Versioned ||
        result.isAppOf ``LegalModel.EnumerationMapping ||
        result.isConstOf ``LegalModel.HistoricalQuotationProjection ||
        result.isAppOf ``CnLaw.Edition.Family ||
        result.isAppOf ``CnLaw.Organization.IdentityNames ||
        result.isAppOf ``CnLaw.Organization.OrganizationReferences ||
        result.isAppOf ``CnLaw.Organization.IdentityDistinction)
      if preExistingIncompatible then
        errors := errors.push s!"{n}: incompatible classification"
      else if newAuxIncompatible then
        if antiBypassAdvisory then
          IO.println s!"REVIEW transition #2348: {n}: incompatible classification"
        else
          errors := errors.push s!"{n}: incompatible classification"
      else if model then
        let ctors ← enumerationConstructors n
        unless ctors.isEmpty do
          let action := actionTypeTag.hasTag env n
          let nonAction := nonActionTypeTag.hasTag env n
          if action == nonAction then
            errors := errors.push s!"{n}: choose exactly one legal_action or legal_non_action representation role"
          else if action && (actionAdapters.getD n #[]).size != 1 then
            errors := errors.push s!"{n}: missing unique source-bound Shared action adapter"
        for ctor in ctors do
          if let some reason := auxiliaryTag.getParam? env ctor then
            if mappedConstructors.contains ctor then
              errors := errors.push s!"{ctor}: mapped statutory constructor cannot be auxiliary"
            else
              IO.println s!"REVIEW auxiliary constructor {ctor}: {reason}"
          else unless mappedConstructors.contains ctor do
            errors := errors.push s!"{ctor}: missing source-bound enumeration constructor mapping"
        unless judgmentCovered.contains n do
          errors := errors.push s!"{n}: no complete LegalModel association in modeled value"
      else if source then
        let s ← Meta.evalExpr SourceText (mkConst ``SourceText) (mkConst n)
        unless validAnchor s.provision s.quotation && knownEdition s.provision do
          errors := errors.push s!"{n}: incomplete source anchor"
        match NormSemanticsPilot.quotationCoverage s
            (NormSemanticsPilot.verifiedCompleteSource? s structures completeSources) with
        | .complete => pure ()
        | .excerpt | .mismatch =>
          let issue := s!"{n}: standalone legal_source must quote the complete verified structural unit; inline a verified excerpt in the model"
          strictErrors := strictErrors.push issue
          errors := errors.push issue
        | .unavailableEvidence =>
          IO.println s!"REVIEW {n}: independent complete source text unavailable; completeness not verified"
        let users := (sourceUsers.getD n #[]).filter (fun u => moduleOf env u == m)
        if users.size == 1 then
          IO.println s!"REVIEW {n}: one compiled local source consumer; inline at first binding unless review evidence requires a separate declaration"
      else if versionMetadata then
        pure () -- family registration and its identity type are classified directly
      else if projection then
        pure () -- exact model association already checked, never a coverage root
      else if auxiliary then
        IO.println s!"REVIEW auxiliary {n}: {(auxiliaryTag.getParam? env n).getD ""}"
      else if reading && covered.contains n then pure ()
      else
        errors := errors.push s!"{n}: unclassified authored declaration"
    IO.println s!"ARCHITECTURE {if errors.size == before then "PASS" else "REVIEW"} {m}: {errors.size - before} issue(s)"
  for e in errors do IO.println s!"ERROR {e}"
  if strictValidity && !strictErrors.isEmpty then
    throwError "{strictErrors.size} independent edition/validity or deprecation structural errors"
  unless errors.isEmpty || advisory do throwError "{errors.size} structural conformance errors"
  IO.println s!"Semantics architecture: {modules.length} module(s), {errors.size} structural issue(s) (not a legal verdict)"
