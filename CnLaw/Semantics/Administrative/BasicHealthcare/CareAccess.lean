import CnLaw.Kernel.LegalModel.Attributes
import CnLaw.Kernel.Organization

/-!
# 中华人民共和国基本医疗卫生与健康促进法（2019-12-28 通过，2020-06-01 施行）
https://www.samr.gov.cn/zw/zfxxgk/fdzdgknr/bgt/art/2023/art_284ca04787a946ecbb4161718dfd04f2.html

第27、30、35、32条按同一次服务核对急救、转诊与知情同意。
第38、41条按同一机构核对举办手续和政策待遇。三值仅回答各处标明的问题，
主体不符或未核定时不评价该主体的履行或违法情况。无处罚、执业许可或支付结论。
-/

namespace CnLaw.Semantics.BasicHealthcare.CareAccess
open CnLaw CnLaw.Organization

@[legal_auxiliary "三值析取成立的通用证明"]
private theorem either (a b : FactStatus) :
    a.or b = .established ↔ a = .established ∨ b = .established := by
  cases a <;> cases b <;> decide

/-- 事由分别归属于拒绝、拖延，避免将一次欠费与另一次延误拼接。 -/
@[legal_model] def emergency :
    LegalModel (FactStatus → FactStatus → FactStatus → FactStatus → FactStatus) :=
  ⟨{ source := .inEdition ⟨"cn_04_071", "2019-12-28"⟩ 27 "3"
       "急救中心（站）不得以未付费为由拒绝或者拖延为急危重症患者提供急救服务。"
     methods := [.literal]
     conclusion := "急危重症患者遭遇任一以未付费为由的拒救或拖延，即命中本禁令。"
     scopeNote := "只核急救中心（站）的这一禁令，不评价其他拒救事由。"
     externalFacts := ["中心（站）身份、急危重症、因未付费拒救、因未付费拖延。"] },
   fun station critical refusal delay =>
     if station = .established then critical.and (refusal.or delay) else .undetermined⟩

theorem emergency_iff (s c r d : FactStatus) :
    emergency.expected s c r d = .established ↔
      s = .established ∧ c = .established ∧ (r = .established ∨ d = .established) := by
  cases s <;> simp [emergency, FactStatus.and_eq_established_iff, either]

theorem emergency_unresolved (s c r d : FactStatus) (h : s ≠ .established) :
    emergency.expected s c r d = .undetermined := by simp [emergency, h]

example : emergency.expected .established .established .negated .established = .established ∧
    emergency.expected .established .established .negated .undetermined = .undetermined := by decide

/-- 分级诊疗中引导基层首诊的对象，限定在基本医疗服务。 -/
@[legal_model] def firstContact : LegalModel (FactStatus → FactStatus → FactStatus) :=
  ⟨{ source := .inEdition ⟨"cn_04_071", "2019-12-28"⟩ 30 "1"
       "国家推进基本医疗服务实行分级诊疗制度，引导非急诊患者首先到基层医疗卫生机构就诊"
     methods := [.literal]
     conclusion := "基本医疗服务与非急诊共同限定这项引导的范围。"
     scopeNote := "不从引导推导拒诊权或强制首诊。"
     externalFacts := ["基本医疗服务、急诊属性。"] },
   fun basic urgent => basic.and urgent.not⟩

theorem guidance_iff (b u : FactStatus) :
    firstContact.expected b u = .established ↔ b = .established ∧ u = .negated := by
  cases b <;> cases u <;> decide

/-- 分别核对基层接收医院转诊、向医院转出两项服务的对象范围。 -/
@[legal_model] def referral :
    LegalModel (FactStatus → FactStatus → FactStatus → FactStatus × FactStatus) :=
  ⟨{ source := .inEdition ⟨"cn_04_071", "2019-12-28"⟩ 35 "1"
       "基层医疗卫生机构主要提供预防、保健、健康教育、疾病管理，为居民建立健康档案，常见病、多发病的诊疗以及部分疾病的康复、护理，接收医院转诊患者，向医院转诊超出自身服务能力的患者等基本医疗卫生服务。"
     methods := [.literal, .systematic]
     supporting := [⟨firstContact.reading.source, .relatedProvision, "首诊引导与转诊服务分别判断。"⟩]
     conclusion := "超出自身服务能力限定向医院转诊，不限定接收医院转诊患者。"
     scopeNote := "只查两项主要服务的对象，不决定转诊审核结果或穷尽其他服务。"
     externalFacts := ["基层机构身份、医院转来、超出该基层机构服务能力。"] },
   fun primary incoming beyond =>
     if primary = .established then (incoming, beyond) else (.undetermined, .undetermined)⟩

/-- 非急诊首诊引导与超能力上转可以同时成立，是否由医院转来不限制上转。 -/
theorem guidance_and_referral (b u incoming beyond : FactStatus) :
    (firstContact.expected b u = .established ∧
      (referral.expected .established incoming beyond).2 = .established) ↔
      (b = .established ∧ u = .negated) ∧ beyond = .established := by
  rw [guidance_iff]
  rfl

theorem referral_scope (s i b : FactStatus) :
    (referral.expected s i b).1 = .established ↔
      s = .established ∧ i = .established := by cases s <;> simp [referral]

example : firstContact.expected .established .established = .negated ∧
    referral.expected .established .negated .established = (.negated, .established) := by decide

/-- 需要实施的诊疗项目类别，可同时需要多项。 -/
@[legal_model, legal_non_action] inductive Procedure where
  | surgery
  | specialExam
  | specialTreatment
  deriving DecidableEq

@[legal_model] def procedures : LegalModel (List Procedure) :=
  ⟨{ source := .inEdition ⟨"cn_04_071", "2019-12-28"⟩ 32 "2"
       "需要实施手术、特殊检查、特殊治疗的"
     methods := [.literal]
     conclusion := "三类任一有实施需要即可进入本款审查。"
     scopeNote := "仅指第二款特别说明的触发项目。" },
   [.surgery, .specialExam, .specialTreatment]⟩

@[legal_model] def procedureTerms : LegalModel.EnumerationMapping procedures where
  entries := [("手术", [.surgery]), ("特殊检查", [.specialExam]), ("特殊治疗", [.specialTreatment])]

@[legal_model] structure Encounter where
  staff : FactStatus -- 医疗卫生人员
  needed : Procedure → FactStatus
  specialLaw : FactStatus -- 另有适用且改变本款程序的法律规定
  impossible : FactStatus -- 不能向患者说明
  unsuitable : FactStatus -- 不宜向患者说明

/-- 仅判断本款通常程序下应向谁说明并取得同意，依次为患者、近亲属。 -/
@[legal_model] def recipients : LegalModel (Encounter → FactStatus × FactStatus) :=
  ⟨{ source := .inEdition ⟨"cn_04_071", "2019-12-28"⟩ 32 "2"
       "需要实施手术、特殊检查、特殊治疗的，医疗卫生人员应当及时向患者说明医疗风险、替代医疗方案等情况，并取得其同意；不能或者不宜向患者说明的，应当向患者的近亲属说明，并取得其同意。法律另有规定的，依照其规定。"
     methods := [.literal]
     conclusion := "不能与不宜择一即转向近亲属。另法改变程序或尚待查证时，两项均留待另核。"
     scopeNote := "不以急诊自动替代同意，不判断其他法律的批准和实施条件。"
     externalFacts := ["人员身份、各项目必要性、另法适用、不能或不宜说明。"] },
   fun f =>
     let n := f.needed
     let required := (n .surgery).or ((n .specialExam).or (n .specialTreatment))
     let substitute := f.impossible.or f.unsuitable
     if f.staff = .established ∧ f.specialLaw = .negated then
       (required.and substitute.not, required.and substitute)
     else (.undetermined, .undetermined)⟩

theorem kin_iff (f : Encounter) :
    (recipients.expected f).2 = .established ↔
      (f.staff = .established ∧ f.specialLaw = .negated) ∧
      (∃ p ∈ procedures.expected, f.needed p = .established) ∧
      (f.impossible = .established ∨ f.unsuitable = .established) := by
  simp only [recipients, procedures]
  split <;> simp_all [FactStatus.and_eq_established_iff, either]

theorem patient_iff (f : Encounter) :
    (recipients.expected f).1 = .established ↔
      (f.staff = .established ∧ f.specialLaw = .negated) ∧
      (∃ p ∈ procedures.expected, f.needed p = .established) ∧
      (f.impossible = .negated ∧ f.unsuitable = .negated) := by
  have neg (x : FactStatus) : x.not = .established ↔ x = .negated := by cases x <;> decide
  simp only [recipients, procedures]
  split <;> simp_all [FactStatus.and_eq_established_iff, either, FactStatus.or_eq_negated_iff]

theorem defer_to_other_law (f : Encounter) (h : f.specialLaw ≠ .negated) :
    recipients.expected f = (.undetermined, .undetermined) := by simp [recipients, h]

/-- 同次诊疗的程序记录。其他必要内容按个案核定，无其他要求时该项满足。
亲属说明的内容与时点由外部按适用规则核定，不在替代分句添加固定时限。 -/
@[legal_model] structure Record where
  timely : FactStatus -- 及时向患者说明
  risks : FactStatus -- 已向患者说明医疗风险
  alternatives : FactStatus -- 已向患者说明替代医疗方案
  otherContent : FactStatus
  patientConsent : FactStatus -- 患者本人同意
  kinInformed : FactStatus -- 已向近亲属说明
  kinConsent : FactStatus -- 同一近亲属同意

/-- 选定对象后才核程序。不能说明与已有患者说明相冲突时留待核实。 -/
@[legal_model] def consent : LegalModel (Encounter → Record → FactStatus) :=
  ⟨{ source := recipients.reading.source
     methods := [.literal]
     conclusion := "说明与同意须对应同一对象，患者路径还须及时说明风险、替代方案等。"
     scopeNote := "只在路径确定且记录一致时评价该路径，不判断治疗本身是否合法。"
     externalFacts := ["同一时点的说明能力、各项说明和相应同意，其他必要内容是否满足。"] },
   fun f r =>
     let route := recipients.expected f
     if f.impossible = .established ∧
         (r.timely = .established ∨ r.risks = .established ∨ r.alternatives = .established) then
       .undetermined
     else if route.1 = .established then
       FactStatus.all [r.timely, r.risks, r.alternatives, r.otherContent, r.patientConsent]
     else if route.2 = .established then r.kinInformed.and r.kinConsent
     else .undetermined⟩

theorem patient_requirements (f : Encounter) (r : Record)
    (h : (recipients.expected f).1 = .established) :
    consent.expected f r = .established ↔
      r.timely = .established ∧ r.risks = .established ∧ r.alternatives = .established ∧
      r.otherContent = .established ∧ r.patientConsent = .established := by
  have hi := ((patient_iff f).mp h).2.2.1
  simp [consent, h, hi, FactStatus.all, FactStatus.and_eq_established_iff]

theorem kin_requirements (f : Encounter) (r : Record)
    (h : (recipients.expected f).2 = .established) :
    consent.expected f r = .established ↔
      ¬ (f.impossible = .established ∧
        (r.timely = .established ∨ r.risks = .established ∨ r.alternatives = .established)) ∧
      r.kinInformed = .established ∧ r.kinConsent = .established := by
  have hn : (recipients.expected f).1 ≠ .established := by
    intro hp
    obtain ⟨a, b⟩ := ((patient_iff f).mp hp).2.2
    have x := ((kin_iff f).mp h).2.2
    simp [a, b] at x
  simp only [consent, h, hn, ite_false, ite_true]
  split <;> simp_all [FactStatus.and_eq_established_iff]

theorem no_selected_route (f : Encounter) (r : Record)
    (hp : (recipients.expected f).1 ≠ .established)
    (hk : (recipients.expected f).2 ≠ .established) :
    consent.expected f r = .undetermined := by simp [consent, hp, hk]

example :
    let f : Encounter := ⟨.established, fun | .specialExam => .established | _ => .negated,
      .negated, .negated, .established⟩
    let r : Record := ⟨.established, .established, .established, .established,
      .established, .established, .negated⟩
    consent.expected f r = .negated ∧
    consent.expected { f with unsuitable := .negated } r = .established ∧
    consent.expected { f with impossible := .established } r = .undetermined ∧
    consent.expected { f with unsuitable := .undetermined } r = .undetermined := by decide

/-- 第38条第1款各项按整项输入，第一、二项内的标准均须满足。
其他条件指全部适用的法定附加条件，确无附加条件与尚未查明有别。 -/
@[legal_model] structure Establishment where
  medical : FactStatus -- 所办对象为医疗机构
  nameOrganizationSite : FactStatus
  resourcesAndStaff : FactStatus
  rules : FactStatus
  civilCapacity : FactStatus
  otherRequirements : FactStatus
  approvalRoute : FactStatus -- 已核明本次适用审批则肯定，适用备案则否定，待核或冲突则未定
  approved : FactStatus
  filed : FactStatus

@[legal_model] def opening : LegalModel (Establishment → FactStatus × FactStatus) :=
  ⟨{ source := .inEdition ⟨"cn_04_071", "2019-12-28"⟩ 38 "1"
       "举办医疗机构，应当具备下列条件，按照国家有关规定办理审批或者备案手续："
     methods := [.literal]
     supporting := [
       ⟨.inEdition ⟨"cn_04_071", "2019-12-28"⟩ 38 "1.1" "（一）有符合规定的名称、组织机构和场所；",
         .relatedProvision, "名称、组织机构及场所。"⟩,
       ⟨.inEdition ⟨"cn_04_071", "2019-12-28"⟩ 38 "1.2" "（二）有与其开展的业务相适应的经费、设施、设备和医疗卫生人员；",
         .relatedProvision, "业务所需资源与人员。"⟩,
       ⟨.inEdition ⟨"cn_04_071", "2019-12-28"⟩ 38 "1.3" "（三）有相应的规章制度；",
         .relatedProvision, "规章制度。"⟩,
       ⟨.inEdition ⟨"cn_04_071", "2019-12-28"⟩ 38 "1.4" "（四）能够独立承担民事责任；",
         .relatedProvision, "独立承担民事责任的能力。"⟩,
       ⟨.inEdition ⟨"cn_04_071", "2019-12-28"⟩ 38 "1.5" "（五）法律、行政法规规定的其他条件。",
         .relatedProvision, "其他法定条件。"⟩]
     conclusion := "先单列五项条件，再合并依法适用的手续。办理另一手续不能自动替代。"
     scopeNote := "仅核第一款，不指定哪些机构适用备案，亦不推定可执业。"
     externalFacts := ["医疗机构属性、五项条件、按国家规定核定的程序及办理情况。"] },
   fun f =>
     let conditions := FactStatus.all [f.nameOrganizationSite, f.resourcesAndStaff, f.rules,
       f.civilCapacity, f.otherRequirements]
     let procedure := match f.approvalRoute with
       | .established => f.approved
       | .negated => f.filed
       | .undetermined => .undetermined
     if f.medical = .established then (conditions, conditions.and procedure)
     else (.undetermined, .undetermined)⟩

theorem opening_iff (f : Establishment) :
    (opening.expected f).2 = .established ↔
      f.medical = .established ∧
      (f.nameOrganizationSite = .established ∧ f.resourcesAndStaff = .established ∧
       f.rules = .established ∧ f.civilCapacity = .established ∧ f.otherRequirements = .established) ∧
      ((f.approvalRoute = .established ∧ f.approved = .established) ∨
       (f.approvalRoute = .negated ∧ f.filed = .established)) := by
  cases h : f.medical <;> cases k : f.approvalRoute <;>
    simp [opening, h, k, FactStatus.all, FactStatus.and_eq_established_iff]

theorem procedure_pending (f : Establishment) (h : (opening.expected f).1 = .established)
    (k : f.approvalRoute = .undetermined) : (opening.expected f).2 = .undetermined := by
  simp only [opening, k] at *
  split at h <;> simp_all [FactStatus.established_and]

example :
    let f : Establishment := ⟨.established, .established, .established, .established,
      .established, .established, .established, .negated, .established⟩
    opening.expected f = (.established, .negated) ∧
    opening.expected { f with approvalRoute := .negated } = (.established, .established) := by decide

/-- 第41条第3款明列的同等待遇政策领域。另有政策须另核依据。 -/
@[legal_model, legal_non_action] inductive Policy where
  | tax
  | subsidy
  | land
  | water
  | electricity
  | gas
  | heating
  deriving DecidableEq

@[legal_model] def policies : LegalModel (List Policy) :=
  ⟨{ source := .inEdition ⟨"cn_04_071", "2019-12-28"⟩ 41 "3"
       "社会力量举办的非营利性医疗卫生机构按照规定享受与政府举办的医疗卫生机构同等的税收、财政补助、用地、用水、用电、用气、用热等政策"
     methods := [.literal]
     conclusion := "七类政策明列，等字所及的其他领域须另有适用依据。"
     scopeNote := "列举不决定具体补助数额或监督管理要求。" },
   [.tax, .subsidy, .land, .water, .electricity, .gas, .heating]⟩

@[legal_model] def policyTerms : LegalModel.EnumerationMapping policies where
  entries := [("税收", [.tax]), ("财政补助", [.subsidy]), ("用地", [.land]),
    ("用水", [.water]), ("用电", [.electricity]), ("用气", [.gas]), ("用热", [.heating])]

/-- 对同一社会力量举办的机构逐领域查有无政策待遇差异。 -/
@[legal_model] structure Comparison where
  socialProvider : FactStatus -- 社会力量举办的医疗卫生机构
  nonprofit : FactStatus
  unequal : Policy → FactStatus -- 按规定与政府办机构相比，政策待遇不同
  otherCovered : FactStatus -- 本次比较的另一政策有适用依据
  otherUnequal : FactStatus -- 同一其他政策待遇不同

@[legal_model] def disparity : LegalModel (Comparison → FactStatus) :=
  ⟨{ source := policies.reading.source
     methods := [.literal]
     conclusion := "社会办非营利机构任一明列领域待遇有别，或另有适用依据且待遇有别，即检出差异。"
     scopeNote := "只核已确认的适格机构及本次比较的政策，不从实际所得金额反推政策差异。"
     externalFacts := ["举办者与非营利性质、按规定逐项对照的结果及其他政策依据。"] },
   fun f =>
     if f.socialProvider = .established ∧ f.nonprofit = .established then
       policies.expected.foldr (fun p acc => (f.unequal p).or acc)
         (f.otherCovered.and f.otherUnequal)
     else .undetermined⟩

theorem disparity_iff (f : Comparison) :
    disparity.expected f = .established ↔
      (f.socialProvider = .established ∧ f.nonprofit = .established) ∧
      ((∃ p ∈ policies.expected, f.unequal p = .established) ∨
       (f.otherCovered = .established ∧ f.otherUnequal = .established)) := by
  simp only [disparity, policies]
  split <;> simp_all [either, FactStatus.and_eq_established_iff, or_assoc]

theorem unlisted_pending (f : Comparison) (s : f.socialProvider = .established)
    (n : f.nonprofit = .established) (h : ∀ p, f.unequal p = .negated)
    (u : f.otherCovered = .undetermined) (d : f.otherUnequal = .established) :
    disparity.expected f = .undetermined := by
  simp [disparity, policies, s, n, h, u, d, FactStatus.and, FactStatus.or]

example :
    let f : Comparison := ⟨.established, .established,
      fun | .heating => .established | _ => .negated, .negated, .undetermined⟩
    disparity.expected f = .established ∧
    disparity.expected { f with nonprofit := .negated } = .undetermined := by decide

-- 独立按审查清单核对条款项位置，防止程序结果不变时引文错挂到相邻条文。
example :
    let sources := [emergency.reading.source, firstContact.reading.source, referral.reading.source,
      procedures.reading.source, recipients.reading.source, consent.reading.source,
      opening.reading.source] ++ opening.reading.supporting.map (·.source) ++
      [policies.reading.source, disparity.reading.source]
    sources.map (fun s => (s.provision.article, s.provision.paragraph)) =
      [(27, "3"), (30, "1"), (35, "1"), (32, "2"), (32, "2"), (32, "2"),
       (38, "1"), (38, "1.1"), (38, "1.2"), (38, "1.3"), (38, "1.4"), (38, "1.5"),
       (41, "3"), (41, "3")] := by decide

end CnLaw.Semantics.BasicHealthcare.CareAccess
