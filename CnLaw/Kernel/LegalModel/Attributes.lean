import CnLaw.Kernel.LegalModel
import CnLaw.Kernel.TemporalValidity
import CnLaw.Kernel.OrganizationIdentity
import Lean.Meta.AppBuilder
import Lean.AddDecl
import Lean.ResolveName
import Lean.Attributes

/-! 模型作者声明的法源绑定属性。仅标记已有类型化绑定，不加载抽取数据。 -/
namespace CnLaw.LawSource
open Lean

/-- 明确声明待形式化的法源；此标记不要求已有 Norm 或已完成模型。 -/
initialize sourceTag : TagAttribute ←
  registerTagAttribute `legal_source "标记原文法源对象" fun decl => do
    let info ← getConstInfo decl
    unless info.type.isConstOf ``SourceText do
      throwError "@[legal_source] requires SourceText: {decl}"

end CnLaw.LawSource

namespace CnLaw.LegalModel
open Lean

/-- 实质法律模型的作者声明。LegalModel 类型直接携带解释和法源，发现器自动识别关联；实际参与法律表述或对照的归纳类型及其他实质定义同样供覆盖审计。 -/
initialize modelTag : TagAttribute ←
  registerTagAttribute `legal_model "标记待绑定法源的实质法律模型" fun decl => do
    let info ← getConstInfo decl
    unless (match info with | .defnInfo _ | .inductInfo _ => true | _ => false) do
      throwError "@[legal_model] requires a model definition or inductive model type: {decl}"

/-- 机关身份或类别的法源名称映射。发现器加载所有标记的候选，
实际归属与引用由编译后的类型和模型判断核对。 -/
initialize organizationTag : TagAttribute ←
  registerTagAttribute `legal_organization "标记具体机关或机关类别的名称映射" fun decl => do
    let info ← getConstInfo decl
    unless info.type.isAppOf ``CnLaw.Organization.IdentityNames do
      throwError "@[legal_organization] requires an IdentityNames declaration: {decl}"

/-- 有限法律角色的机关引用投影；与既有原文列举映射绑定。 -/
initialize organizationUseTag : TagAttribute ←
  registerTagAttribute `legal_organization_use "标记原文映射对共同机关定义的复用" fun decl => do
    let info ← getConstInfo decl
    unless info.type.isAppOf ``CnLaw.Organization.OrganizationReferences do
      throwError "@[legal_organization_use] requires OrganizationReferences: {decl}"

/-- 只在确有独立法源区别两个同名实体时登记。 -/
initialize organizationDistinctionTag : TagAttribute ←
  registerTagAttribute `legal_organization_distinction "标记同名不同机关的法源区别" fun decl => do
    let info ← getConstInfo decl
    unless info.type.isAppOf ``CnLaw.Organization.IdentityDistinction do
      throwError "@[legal_organization_distinction] requires IdentityDistinction: {decl}"

/-- 作者声明明列归纳类型是法律行为类别，用于共享动作适配核验。 -/
initialize actionTypeTag : TagAttribute ←
  registerTagAttribute `legal_action "标记实质法律动作表示类型" fun decl => do
    let info ← getConstInfo decl
    unless (match info with | .inductInfo _ => true | _ => false) do
      throwError "@[legal_action] requires an inductive type: {decl}"

/-- 明列归纳类型不是行为类别（如机关、对象、数量、条件）；不免除法源绑定。 -/
initialize nonActionTypeTag : TagAttribute ←
  registerTagAttribute `legal_non_action "标记非动作的实质法律表示类型" fun decl => do
    let info ← getConstInfo decl
    unless (match info with | .inductInfo _ => true | _ => false) do
      throwError "@[legal_non_action] requires an inductive type: {decl}"

/-- 法条明示的效力事件（按版本及局部范围），不是每个普通规则都要声明。 -/
initialize validityEventTag : TagAttribute ←
  registerTagAttribute `legal_validity_event "标记法源与解释绑定的效力事件模型" fun decl => do
    let info ← getConstInfo decl
    unless (match info with | .defnInfo _ => true | _ => false) do
      throwError "@[legal_validity_event] requires a LegalModel definition: {decl}"

/-- 标记一部规范文件的唯一版别身份关联；既可在共享 Editions，也可在同一专题文件。 -/
initialize editionFamilyTag : TagAttribute ←
  registerTagAttribute `legal_edition_family "标记统一法律版别身份" fun decl => do
    let info ← getConstInfo decl
    unless info.type.isAppOf ``CnLaw.Edition.Family do
      throwError "@[legal_edition_family] requires a direct Edition.Family declaration: {decl}"

/-- 从已有版别选择类型生成可读的点号构造，不声明第二份范围。
只有可证明属于实际集合的无参数归纳构造子才生成；不改变内核 Selection 的成员证明。 -/
initialize editionSelectionTag : TagAttribute ←
  registerTagAttribute `edition_selection "为实际版别集合生成有限构造"
    (applicationTime := .afterCompilation) fun decl => do
    let info ← getConstInfo decl
    let some body := info.value? | throwError "edition_selection requires a Selection alias"
    unless body.isAppOf ``CnLaw.Edition.Selection do
      throwError "edition_selection requires an explicit Edition.Selection alias"
    let args := body.getAppArgs
    let some identity := args[0]?.bind Expr.constName? |
      throwError "edition_selection requires a named identity type"
    let scope := args[1]!
    let inductiveInfo ← getConstInfoInduct identity
    for ctor in inductiveInfo.ctors do
      let ci ← getConstInfoCtor ctor
      if ci.numFields != 0 || ci.numParams != 0 then
        throwError "edition_selection requires unparameterized identity constructors"
      let result ← (do
        let value := mkConst ctor
        let fn := mkApp3 (mkConst ``CnLaw.Edition.select) args[0]! scope value
        let goal ← Meta.mkAppM ``Membership.mem #[scope, value]
        let inst ← Meta.synthInstance (mkApp (mkConst ``Decidable) goal)
        let test := mkApp2 (mkConst ``decide) goal inst
        let reduced ← Meta.withTransparency .all (Meta.whnf test)
        if reduced.isConstOf ``Bool.false then return none
        unless reduced.isConstOf ``Bool.true do
          throwError "edition_selection requires a closed, decidable edition set: {reduced}"
        let proof ← Meta.mkDecideProof goal
        return some (mkApp fn proof)
        : MetaM (Option Expr)).run'
      if let some value := result then
        let name := decl.str ctor.getString!
        let declaration : Declaration := .defnDecl {
          name, levelParams := info.levelParams, type := mkConst decl, value,
          hints := .regular 0, safety := .safe }
        addDecl declaration
        compileDecl declaration

/-- 特定条文变迁（而非整部法律的版别替代）使用已登记的前后定位。 -/
initialize provisionChangeTag : TagAttribute ←
  registerTagAttribute `legal_provision_change "标记法源与解释绑定的条文变迁模型" fun decl => do
    let info ← getConstInfo decl
    unless (match info with | .defnInfo _ => true | _ => false) do
      throwError "@[legal_provision_change] requires a LegalModel definition: {decl}"

/-- 标记由生成入口注入真实抽取的核验描述，不是法律模型或法律辅助判断。
具体类型及其确切模型关联由架构核验验证。 -/
initialize projectionTag : TagAttribute ←
  registerTagAttribute `norm_projection "标记独立抽取核验的类型化专题描述" fun decl => do
    let info ← getConstInfo decl
    unless (match info with | .defnInfo _ => true | _ => false) do
      throwError "@[norm_projection] requires a review descriptor definition: {decl}"

/-- 申请暂缓独立规范对照，不修改法律模型或法源。
仅有标记不产生豁免；核验入口须独立确认维护者已批准这个确切声明及修订。 -/
syntax (name := norm_verify_defer) "norm_verify_defer " str : attr

initialize normVerificationDeferralTag : ParametricAttribute String ←
  registerParametricAttribute {
    name := `norm_verify_defer
    descr := "申请暂缓特定法律模型的 NormVerify 检查（不代表批准）"
    getParam := fun decl stx => do
      let info ← getConstInfo decl
      unless (match info with | .defnInfo _ => info.type.isAppOf ``CnLaw.LegalModel | _ => false) do
        throwError "@[norm_verify_defer] requires a direct LegalModel definition: {decl}"
      match stx with
      | `(attr| norm_verify_defer $reason:str) =>
        let explanation := reason.getString
        if explanation.trimAscii.isEmpty then
          throwError "@[norm_verify_defer] requires a nonempty reason: {decl}"
        return explanation
      | _ => throwError "expected @[norm_verify_defer \"reason\"]"
  }

/-- 明确分类不承载具体法律判断的辅助定义，并保留人工可审阅的理由。
不能用此标记将实质法律模型排除在法源及解释关联之外。 -/
syntax (name := legal_auxiliary) "legal_auxiliary " str : attr

initialize auxiliaryTag : ParametricAttribute String ←
  registerParametricAttribute {
    name := `legal_auxiliary
    descr := "标记非实质法律模型的辅助定义及分类理由"
    getParam := fun decl stx => do
      let info ← getConstInfo decl
      unless (match info with | .defnInfo _ | .inductInfo _ | .thmInfo _ | .ctorInfo _ => true | _ => false) do
        throwError "@[legal_auxiliary] requires a definition, inductive type, constructor or theorem: {decl}"
      match stx with
      | `(attr| legal_auxiliary $reason:str) =>
        let explanation := reason.getString
        if explanation.trimAscii.isEmpty then
          throwError "@[legal_auxiliary] requires a nonempty reason: {decl}"
        return explanation
      | _ => throwError "expected @[legal_auxiliary \"reason\"]"
  }

/-- 内部案例名由同一个版本化模型生成策略确定，作者无需维护索引。 -/
private def versionedCaseNames (decl : Name) : AttrM (Array Name) := do
  let count ← (do
    let expr ← Meta.mkAppM ``LegalModel.Versioned.ruleCount #[mkConst decl]
    let reduced ← Meta.whnf expr
    match reduced with
    | .lit (.natVal n) => pure n
    | _ => throwError "cannot reduce version case count {reduced}"
    : MetaM Nat).run'
  let labels ← (do
    let expr ← Meta.mkAppM ``LegalModel.Versioned.projectionNames #[mkConst decl]
    let mut labels : Array String := #[]
    let mut rest := expr
    for _ in [:count] do
      rest ← Meta.whnf rest
      if rest.isAppOf ``List.nil then break
      unless rest.isAppOf ``List.cons do throwError "cannot reduce version case names"
      let label ← Meta.withTransparency .all (Meta.whnf rest.getAppArgs[1]!)
      let .lit (.strVal value) := label | throwError "case name must be a literal string"
      labels := labels.push value
      rest := rest.getAppArgs[2]!
    pure labels
    : MetaM (Array String)).run'
  return (Array.range count).map fun i =>
    let label := labels[i]?.getD ""
    if label.isEmpty then decl.str s!"case{i}" else decl.getPrefix.str label

/-- 将标准 Lean 版本化模型声明标记为实质模型，并产生可核验的具名案例投影。
投影均为安全定义，不生成法律规则、定理或公理；不依赖全国抽取。 -/
initialize versionedModelTag : TagAttribute ←
  registerTagAttribute `legal_versioned_model "标记统一版本化法律模型"
    (applicationTime := .afterCompilation) fun decl => do
    let info ← getConstInfo decl
    unless info.type.isAppOf ``LegalModel.Versioned do
      throwError "@[legal_versioned_model] requires a Versioned definition: {decl}"
    let cases ← versionedCaseNames decl
    modelTag.setTag decl
    for i in [:cases.size] do
      let caseName := cases[i]!
      let (type,value) ← (do
        let fn ← Meta.mkAppM ``LegalModel.Versioned.caseAt #[mkConst decl, mkNatLit i]
        let .forallE _ goal _ _ ← Meta.whnf (← Meta.inferType fn)
          | throwError "missing version case membership proof"
        let proof ← Meta.mkDecideProof goal
        let value := mkApp fn proof
        pure ((← Meta.inferType value),value)
        : MetaM (Expr × Expr)).run'
      let declaration : Declaration := .defnDecl {
        name := caseName, levelParams := info.levelParams, type, value,
        hints := .regular 0, safety := .safe }
      addDecl declaration
      compileDecl declaration
      modelTag.setTag caseName

/-- 映射模板只自动复用给同一法律、精确同文且模型值定义等价的案例。
作者只声明版本化模型和一次术语映射；变更文本或模型值须另行声明。
若模板附带 OrganizationReferences，则同步复用其类别引用。 -/
syntax (name := legal_versioned_mapping) "legal_versioned_mapping " ident : attr

private def versionedMappingTarget (decl : Name) : AttrM (Name × Option Name) := do
  let info ← getConstInfo decl
  if info.type.isAppOf ``LegalModel.EnumerationMapping then return (decl,none)
  if info.type.isAppOf ``CnLaw.Organization.OrganizationReferences then
    let some mapping := info.type.getAppArgs.back?.bind Expr.constName? |
      throwError "versioned organization mapping requires a named enumeration mapping"
    return (mapping,some decl)
  throwError "legal_versioned_mapping requires EnumerationMapping or OrganizationReferences: {decl}"

private def deriveVersionedMappings (decl group : Name) : AttrM Unit := do
  unless versionedModelTag.hasTag (← getEnv) group do
    throwError "legal_versioned_mapping requires a marked versioned model: {group}"
  unless ((← getEnv).getModuleIdxFor? group).isNone do
    throwError "declare shared mapping with its versioned model, not in an importing module: {group}"
  let (seed,refs) ← versionedMappingTarget decl
  let mappingInfo ← getConstInfo seed
  let some seedModel := mappingInfo.type.getAppArgs.back?.bind Expr.constName? |
    throwError "versioned mapping requires a named seed model: {seed}"
  let α := mappingInfo.type.getAppArgs[0]!
  let mut matched := false
  for caseName in ← versionedCaseNames group do
    let candidate ← (do
      let target := mkConst caseName
      let original := mkConst seedModel
      let same (field : Name) := do
        let a ← Meta.mkAppM field #[target]
        let b ← Meta.mkAppM field #[original]
        Meta.withTransparency .all (Meta.isDefEq a b)
      let targetProvision ← Meta.mkAppM ``LegalModel.provision #[target]
      let originalProvision ← Meta.mkAppM ``LegalModel.provision #[original]
      let a ← Meta.mkAppM ``CnLaw.LawSource.Provision.law #[targetProvision]
      let b ← Meta.mkAppM ``CnLaw.LawSource.Provision.law #[originalProvision]
      unless ← Meta.withTransparency .all (Meta.isDefEq a b) do return none
      unless ← same ``LegalModel.quotation do return none
      unless ← same ``LegalModel.expected do return none
      let expected ← Meta.mkAppM ``LegalModel.expected #[original]
      let proof ← Meta.mkEqRefl expected
      let value ← Meta.mkAppOptM ``LegalModel.EnumerationMapping.rebind
        #[some α,some original,some target,some (mkConst seed),some proof]
      return some ((← Meta.inferType value),value)
      : MetaM (Option (Expr × Expr))).run'
    if let some (type,value) := candidate then
      matched := true
      if caseName == seedModel then continue
      let name := caseName.str "sharedMapping"
      if (← getEnv).contains name then
        let previous ← getConstInfo name
        let same ← (do
          let a ← Meta.mkAppM ``LegalModel.EnumerationMapping.entries #[mkConst name]
          let b ← Meta.mkAppM ``LegalModel.EnumerationMapping.entries #[mkConst seed]
          Meta.withTransparency .all (Meta.isDefEq a b) : MetaM Bool).run'
        unless same do throwError "incompatible shared mappings for version case {caseName}; supply a distinct audited model"
        unless previous.type.isAppOf ``LegalModel.EnumerationMapping do
          throwError "reserved shared mapping name {name}"
      else
        let declaration : Declaration := .defnDecl {
          name, levelParams := mappingInfo.levelParams, type, value,
          hints := .regular 0, safety := .safe }
        addDecl declaration
        compileDecl declaration
        modelTag.setTag name
      if let some ref := refs then
        let refName := name.str "organizationRefs"
        let (refType,refValue) ← (do
          let referent ← Meta.mkAppM ``CnLaw.Organization.OrganizationReferences.referent #[mkConst ref]
          let value ← Meta.mkAppOptM ``CnLaw.Organization.OrganizationReferences.mk
            #[some α,some (mkConst caseName),some (mkConst name),some referent]
          pure ((← Meta.inferType value),value) : MetaM (Expr × Expr)).run'
        if (← getEnv).contains refName then
          throwError "duplicate shared organization reference for {caseName}"
        let declaration : Declaration := .defnDecl {
          name := refName, levelParams := mappingInfo.levelParams, type := refType, value := refValue,
          hints := .regular 0, safety := .safe }
        addDecl declaration
        compileDecl declaration
        modelTag.setTag refName
        organizationUseTag.setTag refName
  unless matched do throwError "no exact same-text, same-value version matched mapping {seed}"

initialize versionedMappingTag : ParametricAttribute Name ←
  registerParametricAttribute {
    name := `legal_versioned_mapping
    descr := "同文同义的版本化模型自动复用术语与机关引用映射"
    applicationTime := .afterCompilation
    getParam := fun decl stx => do
      match stx with
      | `(attr| legal_versioned_mapping $group:ident) =>
        let name ← resolveGlobalConstNoOverload group
        deriveVersionedMappings decl name
        pure name
      | _ => throwError "expected @[legal_versioned_mapping versionedModel]"
  }

end CnLaw.LegalModel
