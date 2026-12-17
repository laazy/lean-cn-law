import CnLawNormVerify.Comparison
import CnLaw.Kernel.LegalModel
import CnLaw.Kernel.OrganizationIdentity
import CnLaw.Kernel.InterpretationReview

/-! 经人工核对的抽取记录与语义值之间的有限映射。法源、版本及释义由调用方提供。
完全相同的证据记录有多种映射时返回待定，不选取第一条。 -/
namespace CnLawNormVerify
open CnLaw CnLaw.LawSource CnLaw.LegalModel

structure EvidenceRow (α : Type) where
  record : Norm
  meaning : α

/-- 单条记录的严格适配。包含引句、条件、例外、时间、数量、范围及引用。
用于已核定的表达；更宽的等价关系由各比较方面另行证明。 -/
def decodeReviewed (evidence : List (EvidenceRow α)) (rules : List Norm) : Option α := do
  let [r] := rules | none
  let [entry] := evidence.filter (fun e => e.record == r) | none
  return entry.meaning

/-- 比较明列项，允许顺序不同，同时保留重复次数。词项的切分和已核定的释义由调用方提供。 -/
def compareEnumeration [DecidableEq α] (tokens : List String) (decode : String → Option α)
    (expected : List α) : Option Bool := do
  let actual ← tokens.mapM decode
  return decide (actual.Perm expected)

/-- 通用明列动作投影。词语、切分、类型化解码及期望均由相应来源模型提供；
未审阅的其他结构字段返回待定，不把表面相同当作整个规范一致。
引文及版本由调用方独立检查。 -/
def compareEnumeratedRecord [DecidableEq α] (r : Norm) (kind : NKind) (actor : String)
    (conditions exceptions : List String) (decode : String → Option (List α))
    (expected : List α) (focus : EnumerationFocus := .statement)
    (territory timing quantity : Option String := none) : Option Bool := do
  guard (r.cond == conditions && r.exc == exceptions && r.when == timing.getD "" &&
    r.amt == quantity.getD "" && r.scope == territory.getD "" && r.refs.isEmpty)
  let (actualText, fixedMatches) := match focus with
    | .statement => (r.what,r.who == actor)
    | .subject statement => (r.who,r.what == statement)
  let actual ← decode actualText
  return r.kind == kind && fixedMatches && decide (actual.Perm expected)

/-- 由审核方提供已辨认的主体范围表达；其他字段须与审核记录完整一致。
未知表达、引句偏差、未读或非唯一记录返回待定。 -/
def compareReviewedScope [DecidableEq α] (binding : LegalModel (List α))
    (template : Norm) (phrases : List (String × List α)) (source : Lookup) : Option Bool := do
  guard (template.quote == binding.quotation)
  let actual ← source.decode (decodeReviewed (phrases.map fun (phrase, meaning) =>
    ⟨{template with who := phrase}, meaning⟩))
  return decide (actual.Perm binding.expected)

def compareReviewedValue [DecidableEq α] (binding : LegalModel α)
    (evidence : List (EvidenceRow α)) (source : Lookup) : Option Bool := do
  let actual ← source.decode (decodeReviewed (evidence.filter (fun e => e.record.quote == binding.quotation)))
  return decide (actual = binding.expected)

private def relationKind : EnumerationRelation → NKind
  | .authority => .power
  | .procedure => .procedure
  | .composition => .definition
  | .duty => .duty
  | .permission => .permission
  | .prohibition => .prohibition
  | .purpose => .purpose
  | .right => .right
  | .exemption => .exemption
  | .other => .other

private def projectionQuote (model : LegalModel (List α))
    (projection : LegalModel.EnumerationProjection model) : String :=
  if projection.joinPrintedLines then String.join (model.quotation.splitOn "\n") else model.quotation

/-- Explicit reconstruction of omitted inter-record punctuation. Exact source
text remains bound independently; arbitrary words and wrong separator count fail. -/
private def joinRecordQuotes (separators quotes : List String) : Option String := do
  if separators.isEmpty then return String.join quotes
  let first :: rest := quotes | none
  guard (rest.length == separators.length)
  guard (separators.all (fun s =>
    !s.isEmpty && s.toList.all (fun c => ['，','；','。','、','：',',',';'].contains c)))
  return first ++ String.join ((separators.zip rest).map (fun (sep,quote) => sep ++ quote))

private def projectionCombinedQuote (projection : LegalModel.EnumerationProjection model)
    (quotes : List String) : Option String := joinRecordQuotes projection.recordSeparators quotes

example : joinRecordQuotes ["，"] ["甲","乙。"] = some "甲，乙。" ∧
    joinRecordQuotes ["但"] ["甲","乙。"] = none ∧
    joinRecordQuotes ["，","；"] ["甲","乙。"] = none := by decide

private def projectionRows (model : LegalModel (List α))
    (projection : LegalModel.EnumerationProjection model) (snapshot : Snapshot) : Option (List Norm) :=
  let sourceQuote := projectionQuote model projection
  (lookup model.provision snapshot).decode (fun rs =>
    if rs.length == 1 || projectionCombinedQuote projection (rs.map Norm.quote) == some sourceQuote then some rs
    else
      match rs.filter (·.quote == sourceQuote) with
      | [r] => some [r]
      | _ => none)

private def projectionRecord (model : LegalModel (List α))
    (projection : LegalModel.EnumerationProjection model) (snapshot : Snapshot) : Option Norm := do
  let rs ← projectionRows model projection snapshot
  guard (decide ((rs.map Norm.kind).Perm (projection.paragraphRelations.map relationKind)))
  let sameKind := rs.filter (fun r => r.kind == relationKind projection.relation)
  -- A paragraph may contain distinct records of the same relation. Only a
  -- supplied exact subject can disambiguate them; absence/duplicates remain
  -- unresolved. A unique kind is still compared against the expected actor.
  match sameKind with
  | [r] => some r
  | _ =>
    let candidates := match projection.focus with
      | .statement => if projection.actor.isEmpty then [] else sameKind.filter (fun r => r.who == projection.actor)
      | .subject statement => if statement.isEmpty then [] else sameKind.filter (fun r => r.what == statement)
    let [r] := candidates | none
    return r

/-- 统领句只确认共同主体与法律行为类别，不产生任何子项的已核验标记。
只取实际父款的明列项号，不用缺失或普通非编号句的记录冒充列举。 -/
private def introductionRows (model : LegalModel (List α)) (snapshot : Snapshot) : Option (List Norm) := do
  let .found rows := lookup model.provision snapshot | none
  guard (!rows.isEmpty && rows.all (fun r => (NormSemanticsPilot.singlePrintedItem? r.quote).isSome))
  return rows

private def compareIntroduction [DecidableEq α] (model : LegalModel (List α))
    (projection : LegalModel.EnumerationProjection model) (rows : List Norm) : Option Bool := do
  let suffix ← projection.introductionSuffix
  guard (!projection.actor.isEmpty && !rows.isEmpty && suffix.endsWith "：" &&
    model.quotation == projection.actor ++ suffix &&
    projection.focus == .statement && projection.paragraphRelations == [projection.relation] &&
    projection.prerequisites.isEmpty && projection.exceptions.isEmpty &&
    projection.territorialScope.isNone && projection.proceduralTiming.isNone &&
    projection.quantityConstraint.isNone && !projection.joinPrintedLines &&
    projection.recordSeparators.isEmpty &&
    rows.all (fun r => (NormSemanticsPilot.singlePrintedItem? r.quote).isSome))
  let values ← projection.decode (projection.actor ++ suffix)
  return rows.all (fun r => r.who == projection.actor && r.kind == relationKind projection.relation) &&
    decide (values.Perm model.expected)

-- Generated drivers invoke these entry points with hundreds of distinct
-- DecidableEq instances. Compile each body once for the interpreter.
@[nospecialize] def introductionVerified [DecidableEq α] (model : LegalModel (List α))
    (projection : LegalModel.EnumerationProjection model) (snapshot : Snapshot) : Bool :=
  projection.introductionSuffix.isSome &&
    (introductionRows model snapshot >>= compareIntroduction model projection) == some true

private def introductionRegressions [DecidableEq α] (model : LegalModel (List α))
    (projection : LegalModel.EnumerationProjection model) (snapshot : Snapshot) : List Bool :=
  let rows := introductionRows model snapshot
  let compare (edit : Norm → Norm) :=
    rows.bind (fun records => compareIntroduction model projection (records.map edit))
  [compare id == some true,
    compare (fun r => {r with who := r.who ++ "synthetic-other"}) == some false,
    compare (fun r => {r with kind := if r.kind == .power then .duty else .power}) == some false,
    compare (fun r => {r with quote := "synthetic-no-item"}) == none,
    !introductionVerified model projection {snapshot with items := []}] ++
  (if projection.auditModelOmissions then model.expected.map fun value =>
    (projection.introductionSuffix.bind (fun suffix => projection.decode (projection.actor ++ suffix))).any
      (fun actual => !decide (actual.Perm (model.expected.filter (fun x => decide (x ≠ value))))) else [])

/-- 独立抽取回归。语句改写和主体反例由类型化专题描述供给；
额外不受支持的范围、缺失前提和缺失快照统一检查。 -/
@[nospecialize] def enumerationProjectionRegressions [DecidableEq α] (model : LegalModel (List α))
    (projection : LegalModel.EnumerationProjection model) (snapshot : Snapshot) : List Bool :=
  if projection.introductionSuffix.isSome then introductionRegressions model projection snapshot else
  let kind := relationKind projection.relation
  let sourceQuote := projectionQuote model projection
  let scopedRows := projectionRows model projection snapshot
  let rows := projectionRecord model projection snapshot
  let compare (edit : Norm → Norm) : Option Bool := do
    let r ← rows
    compareEnumeratedRecord (edit r) kind projection.actor projection.prerequisites projection.exceptions
      projection.decode model.expected projection.focus projection.territorialScope projection.proceduralTiming projection.quantityConstraint
  -- Exact quotation evidence is an independent first result, distinct from
  -- the typed structured comparison and its mutations.
  let quoteMatches (edit : Norm → Norm) :=
    scopedRows.bind (fun rs => projectionCombinedQuote projection (rs.map (fun r => (edit r).quote))) == some sourceQuote
  [quoteMatches id, compare id == some true,
    compare (fun r => {r with scope := "synthetic-unsupported-scope"}) == none,
    (lookup model.provision {snapshot with items := []}).decode some == none] ++
  (if projection.joinPrintedLines then
    [model.quotation != sourceQuote,
      !quoteMatches (fun r => {r with quote := r.quote ++ "。" })]
    else []) ++
  (if projection.prerequisites.isEmpty then [] else
    [compare (fun r => {r with cond := []}) == none]) ++
  (if projection.exceptions.isEmpty then [] else
    [compare (fun r => {r with exc := []}) == none]) ++
  (if projection.territorialScope.isSome then
    [compare (fun r => {r with scope := ""}) == none] else []) ++
  (if projection.proceduralTiming.isSome then
    [compare (fun r => {r with when := ""}) == none] else []) ++
  (if projection.quantityConstraint.isSome then
    [compare (fun r => {r with amt := ""}) == none,
     compare (fun r => {r with amt := "synthetic-different-quantity"}) == none] else []) ++
  (if projection.auditModelOmissions then
    model.expected.map fun value =>
      let omitted := model.expected.filter (fun x => decide (x ≠ value))
      (rows.bind fun record => compareEnumeratedRecord record kind projection.actor
        projection.prerequisites projection.exceptions projection.decode omitted projection.focus projection.territorialScope projection.proceduralTiming projection.quantityConstraint) == some false
    else []) ++
  (projection.variants.map fun (edit, expected) =>
    let editRecord (r : Norm) := match projection.focus with
      | .statement => {r with what := edit r.what}
      | .subject _ => {r with who := edit r.who}
    let changed := rows.any (fun r => editRecord r != r)
    changed && compare editRecord == expected) ++
  (projection.wrongActors.map fun actor => compare (fun r => {r with who := actor}) == some false) ++
  (projection.wrongStatements.map fun text => compare (fun r => {r with what := text}) == some false)

/-- 只比较经核实的主体名称；多个不同的已知身份或未知名称均保留待定。
完整规范的行为、条件、效力和授权需另行核验。 -/
def compareOrganizationActor [DecidableEq α] (expected : α)
    (terms : List (String × α)) (quotation : String) (record : Norm) : Option Bool := do
  guard (record.quote == quotation)
  let [actual] := ((terms.filter (·.1 == record.who)).map Prod.snd).eraseDups | none
  return actual == expected

/-- 自动装配实际主法源对应的主体名称映射检查；不把被设立或提及的机关
误作主体。真实版本和完整引句由独立 Lookup 确定。 -/
@[nospecialize] def organizationActorRegressions [DecidableEq α] (model : LegalModel α)
    (mapping : CnLaw.Organization.IdentityNames model) (snapshot : Snapshot) : List Bool :=
  let terms := mapping.names.map (fun name => (name, model.expected))
  let row := (lookup model.provision snapshot).decode fun rows =>
    match rows.filter (·.quote == model.quotation) with
    | [record] => some record
    | _ => none
  let agrees (edit : Norm → Norm) : Option Bool :=
    row.bind (fun record => compareOrganizationActor model.expected terms model.quotation (edit record))
  [mapping.sourceSubject, agrees id == some true,
    agrees (fun r => {r with who := ""}) == none,
    agrees (fun r => {r with quote := ""}) == none,
    (lookup model.provision {snapshot with edition := ""}).decode some == none] ++
    mapping.names.map (fun name => agrees (fun r => {r with who := name}) == some true)

/-- Synthetic controls: known different identity vs unknown expression;
no choice is made by name order when a spelling has competing meanings. -/
example : compareOrganizationActor 1 [("a",1),("b",2)] "source"
    ⟨.definition,"b","",[],[],"","","",[],"source"⟩ = some false := by decide
example : compareOrganizationActor 1 [("a",1),("a",2)] "source"
    ⟨.definition,"a","",[],[],"","","",[],"source"⟩ = none := by decide

/-- Exact quote of a uniquely located compiled item, independent of projection. -/
def quotationRegressions (source : SourceText) (snapshot : Snapshot) : List Bool :=
  [((lookup source.provision snapshot).decode (fun rs => some (String.join (rs.map Norm.quote)))) ==
    some source.quotation]

/-- 固定历史原文中的引句定位结果。唯一节录不表示整款覆盖，更不是历史 Norm。 -/
inductive HistoricalQuoteEvidence where
  | exactParagraph | uniqueExcerpt | absentOrAmbiguous
  deriving DecidableEq, Repr

/-- 显式条号、款项定位后，再分别报告完整引句或唯一逐字节录。 -/
def historicalQuotationEvidence (witness : HistoricalQuotation) (text : String) : HistoricalQuoteEvidence :=
  let allLines := text.splitOn "\n"
  let lines := allLines.dropWhile (!·.startsWith witness.heading)
  let result : Option String := do
    guard ((allLines.filter (·.startsWith witness.heading)).length == 1)
    match witness.source.provision.paragraph.splitOn "." with
    | [path] =>
        let paragraph ← path.toNat?
        if paragraph == 0 then none
        else if paragraph == 1 then lines.head?.map (fun s => (s.drop witness.heading.length).toString)
        else lines[paragraph - 1]?
    | ["1", item] =>
        let ordinal ← item.toNat?
        let [line] := lines.filter (fun line => NormSemanticsPilot.printedItemOrdinal? line == some ordinal) | none
        return line
    | _ => none
  match result with
  | none => .absentOrAmbiguous
  | some actual =>
      if witness.source.quotation.isEmpty then .absentOrAmbiguous
      else if actual == witness.source.quotation then .exactParagraph
      else if ((List.range actual.length).filter (fun i =>
        ((actual.drop i).toString).startsWith witness.source.quotation)).length == 1 then .uniqueExcerpt
      else .absentOrAmbiguous

/-- 旧入口维持整款精确匹配；唯一节录须经下方显式预期入口，不冒充整款。 -/
def historicalQuotationRegressions (witness : HistoricalQuotation) (text : String) : List Bool :=
  [historicalQuotationEvidence witness text == .exactParagraph]

/-- 自动发现的安全索引入口；丢失登记或错误索引明确失败，不跳过。 -/
def optionalHistoricalQuotationRegressions (witness : Option HistoricalQuotation)
    (text : String) (expected : HistoricalQuoteEvidence) : List Bool :=
  match witness with
  | none => [false]
  | some w => [expected != .absentOrAmbiguous && historicalQuotationEvidence w text == expected]


/- 合成定位控制，包括重叠的重复出现；节录不能通过整款预期。 -/
#guard
    let source : SourceText := ⟨⟨.registered "fixture","v1",1,"1"⟩,"aa"⟩
    historicalQuotationEvidence ⟨source,"Article 1 "⟩ "Article 1 aa" == .exactParagraph &&
    historicalQuotationEvidence ⟨source,"Article 1 "⟩ "Article 1 aa b" == .uniqueExcerpt &&
    historicalQuotationEvidence ⟨source,"Article 1 "⟩ "Article 1 aaa" == .absentOrAmbiguous &&
    historicalQuotationEvidence ⟨source,"Article 1 "⟩ "Article 1 b" == .absentOrAmbiguous &&
    historicalQuotationRegressions ⟨source,"Article 1 "⟩ "Article 1 aa b" == [false] &&
    optionalHistoricalQuotationRegressions none "Article 1 aa" .exactParagraph == [false]


def unavailableExtractionRegressions (source : SourceText) (snapshot : Snapshot) : List Bool :=
  [(lookup source.provision snapshot).decode some == none]

/-! ## 对照发现的可复核状态

原始输入的差异与故意改写的回归失败不是同一判断。以下只诊断实际原始
输入；无法识别或缺证不宣称为语义冲突。 -/
inductive ProjectionDiagnosis where
  | sourceUnavailable
  | quotationMismatchOrAmbiguous
  | recordSelectionUnresolved
  | structuredDivergence
  | structuredUndetermined
  | agrees
  deriving DecidableEq, Repr

@[nospecialize] def enumerationDiagnosis [DecidableEq α] (model : LegalModel (List α))
    (projection : LegalModel.EnumerationProjection model) (snapshot : Snapshot) : ProjectionDiagnosis :=
  if ((lookup model.provision snapshot).decode some).isNone then .sourceUnavailable
  else if projection.introductionSuffix.isSome then
    match introductionRows model snapshot >>= compareIntroduction model projection with
    | some true => .agrees
    | some false => .structuredDivergence
    | none => .structuredUndetermined
  else match projectionRows model projection snapshot with
    | none => .quotationMismatchOrAmbiguous
    | some rows =>
      if projectionCombinedQuote projection (rows.map Norm.quote) != some (projectionQuote model projection) then .quotationMismatchOrAmbiguous
      else match projectionRecord model projection snapshot with
        | none => .recordSelectionUnresolved
        | some record =>
          match compareEnumeratedRecord record (relationKind projection.relation) projection.actor
              projection.prerequisites projection.exceptions projection.decode model.expected projection.focus projection.territorialScope projection.proceduralTiming projection.quantityConstraint with
          | some true => .agrees
          | some false => .structuredDivergence
          | none => .structuredUndetermined

@[nospecialize] def subjectDiagnosis [DecidableEq α] (model : LegalModel α)
    (mapping : CnLaw.Organization.IdentityNames model) (snapshot : Snapshot) : ProjectionDiagnosis :=
  match (lookup model.provision snapshot).decode some with
  | none => .sourceUnavailable
  | some rows =>
    match rows.filter (·.quote == model.quotation) with
    | [record] =>
      match compareOrganizationActor model.expected (mapping.names.map (fun name => (name,model.expected)))
          model.quotation record with
      | some true => if mapping.sourceSubject then .agrees else .structuredUndetermined
      | some false => .structuredDivergence
      | none => .structuredUndetermined
    | _ => .quotationMismatchOrAmbiguous

/-- 工具诊断成为独立审阅对象，原始模型/解释标识仅为关联。
是否具有实质法律意义，由后续复核而非该构造器决定。 -/
def ProjectionDiagnosis.reviewTarget? (diagnosis : ProjectionDiagnosis) (source : Provision)
    (readingId projectionId revision : String) : Option CnLaw.Interpretation.ReviewTarget :=
  if diagnosis == .agrees || revision.isEmpty then none
  else some (CnLaw.Interpretation.ReviewTarget.ofFinding source
    ("norm-projection:" ++ projectionId ++ ":" ++ reprStr diagnosis) revision (some readingId))

/-! ## 实际抽取记录的范围账本

标引引句、主体对照及结构化枚举是不同范围。即使整条所有实际抽取记录
都有投影，也不等价于原文完整或法律解释正确。未抽取的原文另行核查。
-/

inductive RecordAspect where
  | quotation | subject | enumeration
  deriving DecidableEq, Repr

structure RecordEvidence where
  source : Provision
  record : Norm
  aspect : RecordAspect

/-- 仅在精确版本及位置的原文锚中确认引句。此证据不是语义对照。 -/
def quotationEvidence (source : SourceText) (snapshot : Snapshot) : List RecordEvidence :=
  ((lookup source.provision snapshot).decode fun rs =>
    if String.join (rs.map Norm.quote) == source.quotation then some rs
    else match rs.filter (·.quote == source.quotation) with
      | [r] => some [r]
      | _ => none).getD [] |>.map (fun r => ⟨source.provision,r,.quotation⟩)

/-- 仅当真实结构化输入及引文都与声明的投影一致，才记录其实际范围。
同款其他记录不会因为共用引文而自动取得此标记。 -/
@[nospecialize] def enumerationEvidence [DecidableEq α] (model : LegalModel (List α))
    (projection : LegalModel.EnumerationProjection model) (snapshot : Snapshot) : List RecordEvidence :=
  let checked := do
    guard projection.introductionSuffix.isNone
    let rows ← projectionRows model projection snapshot
    guard (projectionCombinedQuote projection (rows.map Norm.quote) == some (projectionQuote model projection))
    let r ← projectionRecord model projection snapshot
    guard (compareEnumeratedRecord r (relationKind projection.relation) projection.actor
      projection.prerequisites projection.exceptions projection.decode model.expected projection.focus projection.territorialScope projection.proceduralTiming projection.quantityConstraint == some true)
    return (⟨model.provision,r,.enumeration⟩ : RecordEvidence)
  checked.toList

@[nospecialize] def subjectEvidence [DecidableEq α] (model : LegalModel α)
    (mapping : CnLaw.Organization.IdentityNames model) (snapshot : Snapshot) : List RecordEvidence :=
  let checked := do
    guard mapping.sourceSubject
    let [r] := (quotationEvidence model.reading.source snapshot).map RecordEvidence.record | none
    let terms := mapping.names.map (fun name => (name,model.expected))
    guard (compareOrganizationActor model.expected terms model.quotation r == some true)
    return (⟨model.provision,r,.subject⟩ : RecordEvidence)
  checked.toList

inductive RecordCoverage where
  | unread | emptyExtraction | noDiscoveredEvidence | quotationOnly | subjectOnly | enumerationProjection
  deriving DecidableEq, Repr

structure RecordCoverageRow where
  path : String
  quote : String
  coverage : RecordCoverage
  deriving DecidableEq, Repr

private def evidenceAt (item : Item) (record : Norm) (snapshot : Snapshot)
    (evidence : RecordEvidence) : Bool :=
  (match evidence.source.law with
    | .registered law => snapshot.acceptsLaw law
    | .pending .. => false) &&
  evidence.source.edition == snapshot.edition &&
  evidence.source.article == item.loc.sec.articleId &&
  evidence.record == record &&
  (evidence.source.paragraph == item.loc.path ||
    (NormSemanticsPilot.singlePrintedItem? record.quote).any
      (fun n => evidence.source.paragraph == item.loc.path ++ "." ++ toString n))

/-- 罗列指定版别条文的实际规范记录。未读和空抽取独立列出，不能当成已覆盖；
未知历史版不构造空通过结果。 -/
def articleRecordCoverage (snapshot : Snapshot) (article : ArticleId)
    (evidence : List RecordEvidence) : List RecordCoverageRow :=
  (snapshot.items.filter (fun i => i.loc.sec.articleId == article &&
    i.loc.sec.lawId == snapshot.law && i.loc.valid)).flatMap fun item =>
      if !item.read then [⟨item.loc.path,"",.unread⟩]
      else if item.rules.isEmpty then [⟨item.loc.path,"",.emptyExtraction⟩]
      else item.rules.map fun record =>
        let aspects := (evidence.filter (evidenceAt item record snapshot)).map (·.aspect)
        let status := if aspects.contains .enumeration then .enumerationProjection
          else if aspects.contains .subject then .subjectOnly
          else if aspects.contains .quotation then .quotationOnly
          else .noDiscoveredEvidence
        ⟨item.loc.path,record.quote,status⟩

/-- 审阅侧读取真实结构化字段；只有同版同条同款且引句唯一的已读记录才返回。
不能从手写模型补造 Norm；不把重复记录或空抽取当作唯一证据。 -/
def RecordCoverageRow.structuredEvidence? (row : RecordCoverageRow) (snapshot : Snapshot)
    (article : ArticleId) : Option Norm := do
  guard (!row.quote.isEmpty)
  let matched := (snapshot.items.filter (fun item => item.read && item.loc.sec.articleId == article &&
    item.loc.path == row.path && item.loc.sec.lawId == snapshot.law && item.loc.valid)).flatMap (fun item => item.rules.filter (fun r => r.quote == row.quote))
  let [record] := matched | none
  return record

/-- 将真实记录的覆盖缺口交给一般复核目标。它只是工程发现，
不是已采纳的法律解释。已核枚举不由此自动创建发现；其他核验类型可用同一目标接口。
记录版本由审核侧提供，不能根据模型名称猜测。 -/
def RecordCoverageRow.reviewTarget? (row : RecordCoverageRow) (snapshot : Snapshot)
    (article : ArticleId) (revision : String) : Option CnLaw.Interpretation.ReviewTarget := do
  guard (!revision.isEmpty)
  let label ← match row.coverage with
    | .unread => some "unread"
    | .emptyExtraction => some "empty-extraction"
    | .noDiscoveredEvidence => some "no-discovered-evidence"
    | .quotationOnly => some "quotation-only"
    | .subjectOnly => some "subject-only"
    | .enumerationProjection => none
  return CnLaw.Interpretation.ReviewTarget.ofFinding
    ⟨.registered snapshot.law,snapshot.edition,article,row.path⟩
    ("norm-coverage:" ++ label ++ ":" ++ row.quote) revision

/-- 统计范围明确为实际抽取记录，不给整条原文打完整覆盖率。 -/
def recordCoverageSummary (rows : List RecordCoverageRow) : String :=
  let count (status : RecordCoverage) := (rows.filter (fun r => r.coverage == status)).length
  s!"rows={rows.length}; enumeration={count .enumerationProjection}; subject-only={count .subjectOnly}; quotation-only={count .quotationOnly}; no-evidence={count .noDiscoveredEvidence}; unread={count .unread}; empty={count .emptyExtraction}"

-- 合成位置：主体投影只覆盖第一条记录；同号错版和同款其他记录不能继承状态。
private def coverageFixture : Sec :=
  { id := "fixture#art1", lawId := "fixture", articleNo := 1, status := .inForce,
    subs := [("1",.inForce)] }

private def coverageRecordA : Norm := {kind := .definition, who := "A", what := "B", quote := "a"}
private def coverageRecordB : Norm := {kind := .duty, who := "A", what := "C", quote := "b"}

example :
    let snap : Snapshot := { law := "fixture", edition := "v1", items := [⟨⟨coverageFixture,"1",some 0⟩,
      [coverageRecordA,coverageRecordB],true⟩] }
    let claims : List RecordEvidence :=
      [⟨⟨.registered "fixture","v1",1,"1"⟩,coverageRecordA,.subject⟩,
       ⟨⟨.registered "fixture","v2",1,"1"⟩,coverageRecordB,.enumeration⟩]
    (articleRecordCoverage snap 1 claims).map RecordCoverageRow.coverage =
      [.subjectOnly,.noDiscoveredEvidence] := by decide

/-- 合成缺口保留实际版别和位置，无关联解释仍可接受复核；
已通过枚举投影的记录不由这个缺口入口生成审阅任务。 -/
example :
    let snapshot : Snapshot := { law := "fixture", edition := "v1", items := [] }
    let row : RecordCoverageRow := ⟨"1","uncovered",.quotationOnly⟩
    (row.reviewTarget? snapshot 1 "code-revision").map (·.provision) =
      some ⟨.registered "fixture","v1",1,"1"⟩ ∧
    ({row with coverage := .enumerationProjection}).reviewTarget? snapshot 1 "code-revision" = none := by decide

end CnLawNormVerify
