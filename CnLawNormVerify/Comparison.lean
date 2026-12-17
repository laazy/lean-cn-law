import CnLaw.Kernel.Norm
import CnLaw.Kernel.LawSource

/-! Law-independent advisory comparison of versioned extracted Norms with a reviewed
projection of a public Semantics model. A decoder must return none outside its scope. -/
namespace NormSemanticsPilot
open CnLaw CnLaw.LawSource

structure Snapshot where
  law : String
  edition : String
  items : List Item
  /-- Reviewed identity links only; edition and original national item identities remain unchanged. -/
  lawAliases : List String := []

def Snapshot.acceptsLaw (s : Snapshot) (law : String) : Bool :=
  law == s.law || s.lawAliases.contains law

/-- 对照快照的来源校验：骨架的法律标识、施行日及抽取记录的定位须匹配。
通过日由审核登记另行提供，不从施行日反推。空快照不得通过。 -/
def snapshotMatchesSource (s : Snapshot) (statute : Statute) (effective : String) : Bool :=
  s.law == statute.id && statute.effectiveDate == effective && !s.items.isEmpty &&
    s.items.all (fun i => i.loc.valid && i.loc.sec.lawId == statute.id)

/-- 印刷项号的有限语法（不解释法律含义）。支持常见的一至九十九；
其他格式不猜测，也不按抽取列表顺序补号。 -/
private def itemNumber (n : Nat) : Option String := do
  guard (0 < n && n < 100)
  let digits := ["","一","二","三","四","五","六","七","八","九"]
  if n < 10 then digits[n]?
  else do
    let tens ← digits[n / 10]?
    let ones ← digits[n % 10]?
    return (if n / 10 == 1 then "" else tens) ++ "十" ++ ones

private def itemMarkers (n : Nat) : List String :=
  (itemNumber n).map (fun label => ["（" ++ label ++ "）", "(" ++ label ++ ")"]) |>.getD []

-- Materialize the same ordered grammar once for all lookups in a snapshot.
private def printedMarkers : List (Nat × String) :=
  (List.range 99).flatMap fun k => (itemMarkers (k + 1)).map fun marker => (k + 1, marker)

private def firstPrintedMarker? (quote : String) : Option (Nat × String) :=
  if quote.startsWith "（" || quote.startsWith "(" then
    printedMarkers.find? (fun entry => quote.startsWith entry.2)
  else none

def printedItemOrdinal? (quote : String) : Option Nat :=
  (firstPrintedMarker? quote).map Prod.fst

/-- 一个印刷项的引文，不把多个编号项的合引猜成单项。 -/
def singlePrintedItem? (quote : String) : Option Nat := do
  let (n, marker) ← firstPrintedMarker? quote
  let rest := (quote.drop marker.length).toString
  if rest.contains "（" || rest.contains "(" then
    guard (!printedMarkers.any (fun entry => rest.contains entry.2))
  return n

/-- 架构门禁只注入已审定骨架的版别身份及摘要，不读取抽取语义值。 -/
structure SourceStructure where
  reference : CnLaw.Edition.Reference
  statute : Statute
  effective : String
  actualDigest : String
  expectedDigest : String

/-- 只从唯一、可核对的骨架读取印刷项号对应的真实结构位置。
多个同号项或缺少结构证据不猜测；引文内容仍由独立核验比较。 -/
def expectedSingleItemPath? (source : SourceText) (structures : List SourceStructure) : Option StructuralPath := do
  let .registered law := source.provision.law | none
  let ordinal ← singlePrintedItem? source.quotation
  let [row] := structures.filter (fun r =>
    r.reference.instrument == law && r.reference.key == source.provision.edition &&
      r.statute.id == law && r.statute.effectiveDate == r.effective &&
      !r.expectedDigest.isEmpty && r.actualDigest == r.expectedDigest) | none
  let [sec] := row.statute.sections.filter (·.articleId == source.provision.article) | none
  let [path] := sec.childPaths.filter (fun path =>
    match path with | [_, n] => n == ordinal && sec.hasPath path | _ => false) | none
  return path

/-- 完整原文证据与抽取文字分开。仅有 Norm 引句不足以证明结构单元全文。 -/
inductive QuotationCoverage where
  | complete | excerpt | mismatch | unavailableEvidence
  deriving DecidableEq, Repr

def quotationCoverage (declared : SourceText) (complete : Option SourceText) : QuotationCoverage :=
  match complete with
  | none => .unavailableEvidence
  | some full =>
    if declared.provision != full.provision || declared.quotation.trimAscii.isEmpty then .mismatch
    else if declared.quotation == full.quotation then .complete
    else if full.quotation.contains declared.quotation then .excerpt
    else .mismatch

/-- 从独立固定正文解析的结构单元，结构清单还须与已审定骨架相符。 -/
structure CompleteSourceEvidence where
  full : SourceText
  paragraphLabels : List String
  childPaths : List StructuralPath

def verifiedCompleteSource? (declared : SourceText) (structures : List SourceStructure)
    (evidence : List CompleteSourceEvidence) : Option SourceText := do
  let .registered law := declared.provision.law | none
  let [row] := structures.filter (fun r =>
    r.reference.instrument == law && r.reference.key == declared.provision.edition &&
      r.statute.id == law && r.statute.effectiveDate == r.effective &&
      !r.expectedDigest.isEmpty && r.actualDigest == r.expectedDigest) | none
  let [sec] := row.statute.sections.filter (·.articleId == declared.provision.article) | none
  let path ← if declared.provision.paragraph == "0" then some []
    else (declared.provision.paragraph.splitOn ".").mapM String.toNat?
  guard (sec.hasPath path)
  guard (declared.provision.paragraph == (if path.isEmpty then "0" else String.intercalate "." (path.map toString)))
  let [entry] := evidence.filter (fun e => e.full.provision == declared.provision &&
    e.paragraphLabels == sec.subs.map Prod.fst &&
    decide (e.childPaths.Perm sec.childPaths)) | none
  return entry.full

inductive Lookup where
  | unregisteredLaw
  | unavailableEdition
  | missingPosition
  | ambiguousPosition
  | unreadPosition
  | found (rules : List Norm)
  /-- 原文项路径存在，但抽取快照仅在父款保存有明确编号的记录。 -/
  | foundThroughParent (parent : String) (rules : List Norm)
  deriving DecidableEq, Repr

/-- 父款回退限于已经登记的真实子路径及抽取文本的明确印刷项号。
不按列表索引猜测，不降级到整款作为该项的证据。 -/
private def numberedChildLookup (p : Provision) (law : String) (s : Snapshot) : Lookup := Id.run do
  let [parent, child] := p.paragraph.splitOn "." | return .missingPosition
  let some k := parent.toNat? | return .missingPosition
  let some n := child.toNat? | return .missingPosition
  if parent != toString k || child != toString n then return .missingPosition
  let parents := s.items.filter (fun i => i.loc.sec.articleId == p.article && i.loc.path == parent &&
    i.loc.sec.lawId == law && i.loc.valid && i.loc.sec.hasPath [k,n])
  match parents with
  | [] => return .missingPosition
  | [i] =>
    if !i.read then return .unreadPosition
    let rules := i.rules.filter (fun r => singlePrintedItem? r.quote == some n)
    if rules.isEmpty then return .missingPosition
    return .foundThroughParent parent rules
  | _ => return .ambiguousPosition

def lookup (p : Provision) (s : Snapshot) : Lookup :=
  match p.law with
  | .pending .. => .unregisteredLaw
  | .registered law =>
    if !s.acceptsLaw law || p.edition != s.edition then .unavailableEdition
    else
      -- Reject unrelated articles before validating a full section path.
      match s.items.filter (fun i =>
        i.loc.sec.articleId == p.article && i.loc.path == p.paragraph &&
        i.loc.sec.lawId == s.law && i.loc.valid) with
      | [] => if p.paragraph.toList.any (· == '.') then numberedChildLookup p s.law s else .missingPosition
      | [i] => if i.read then .found i.rules else .unreadPosition
      | _ => .ambiguousPosition

/-- 合成快照：相同基号、不同印刷形态决不能互相匹配。
此回归不声称存在已抽取的民航规则。 -/
example :
    let sec : Sec := {
      id := "fixture#art91.03"
      lawId := "fixture"
      articleNo := 91
      articleSuffix := .dotted "03" (by decide)
      status := .inForce
      subs := [("1", .inForce)] }
    let rule : Norm := { kind := .other, who := "", what := "synthetic", quote := "synthetic" }
    let snapshot : Snapshot := { law := "fixture", edition := "v1", items := [⟨⟨sec, "1", some 0⟩, [rule], true⟩] }
    let p : Provision := ⟨.registered "fixture", "v1", .dotted 91 "03", "1"⟩
    lookup p snapshot = .found [rule] ∧
      lookup { p with article := .ordinary 91 } snapshot = .missingPosition ∧
      lookup { p with article := .inserted 91 3 } snapshot = .missingPosition ∧
      lookup { p with article := .dotted 91 "3" } snapshot = .missingPosition ∧
      lookup { p with edition := "v0" } snapshot = .unavailableEdition ∧
      lookup { p with law := .registered "reviewed-alias" }
        { snapshot with lawAliases := ["reviewed-alias"] } = .found [rule] ∧
      lookup { p with law := .registered "reviewed-alias", edition := "v0" }
        { snapshot with lawAliases := ["reviewed-alias"] } = .unavailableEdition ∧
      lookup { p with law := .registered "unrelated" }
        { snapshot with lawAliases := ["reviewed-alias"] } = .unavailableEdition := by decide

/-- 历史的成组核验先取已登记的父款，再由见证按各项完整引句筛选。
此入口不返回某个子项的语义一致结论；新的单项核验必须使用精确 lookup。
错误版别、未知子路径仍不得退化成父款。 -/
def lookupRecordedParent (p : Provision) (s : Snapshot) : Lookup :=
  match lookup p s with
  | .foundThroughParent parent _ => lookup { p with paragraph := parent } s
  | result => result

def Lookup.decode (result : Lookup) (review : List Norm → Option α) : Option α :=
  match result with
  | .found rules | .foundThroughParent _ rules => review rules
  | _ => none

/-- Some true/false records agreement/disagreement on the reviewed projection only.
Unavailable source positions and unsupported extractions yield no comparison. -/
def Lookup.agreesWith [DecidableEq α] (result : Lookup) (review : List Norm → Option α)
    (modeled : α) : Option Bool :=
  (result.decode review).map (fun extracted => decide (extracted = modeled))

theorem unavailableEdition_agreesWith [DecidableEq α] (review : List Norm → Option α)
    (modeled : α) : Lookup.unavailableEdition.agreesWith review modeled = none := rfl

end NormSemanticsPilot

-- Public imports for law adapters. The historical pilot names remain usable.
namespace CnLawNormVerify
export NormSemanticsPilot (Snapshot Lookup lookup lookupRecordedParent snapshotMatchesSource)
/-- 名称和独立版别字段联合识别，不把名称本身当作版本。
未知名称、缺版别或不唯一证据均待定。 -/
def compareEditionName (expected : CnLaw.Edition.Reference)
    (names : List CnLaw.Edition.NamedReference) (title : String) (key : Option String) : Option Bool :=
  (CnLaw.Edition.resolveNamed names title key).map (fun actual => actual == expected)

/-- 用真实全国快照的法律身份、独立版别键及骨架法名对照作者的版别名称映射。
这不是抽取规则内容或个案适用的一致性结论。 -/
def editionNameRegressions (family : CnLaw.Edition.Family α) (snapshot : Snapshot)
    (statute : CnLaw.Statute) : List Bool :=
  let expected : CnLaw.Edition.Reference := ⟨family.instrument, snapshot.edition⟩
  let names := family.namedReferences
  let compare := compareEditionName expected names statute.titleZh
  let alternate := names.find? (fun n =>
    n.reference.key != snapshot.edition && n.title == statute.titleZh)
  [statute.id == snapshot.law, snapshot.acceptsLaw family.instrument, compare (some snapshot.edition) == some true, compare none == none,
    compareEditionName expected names (statute.titleZh ++ "（未核对称谓）") (some snapshot.edition) == none] ++
    (alternate.map (fun n => [compare (some n.reference.key) == some false])).getD []

end CnLawNormVerify
