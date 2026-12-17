---

## Emergency care, referrals, consent and provider requirements

[Law of the People’s Republic of China on Basic Medical and Health Care and the Promotion of Health](https://www.samr.gov.cn/zw/zfxxgk/fdzdgknr/bgt/art/2023/art_284ca04787a946ecbb4161718dfd04f2.html) · cn_04_071 · Adopted 2019-12-28 · Effective 2020-06-01 · [NPC list of laws in force, p. 15](https://www.npc.gov.cn/c2/c30834/202603/P020260316580245162685.pdf#page=15)

Module `CnLaw.Semantics.Administrative.BasicHealthcare.CareAccess` · Namespace `CnLaw.Semantics.BasicHealthcare.CareAccess`

| Article | Conditions and limits | Theorems |
| --- | --- | --- |
| 27(3) | For a critically ill patient, either refusal or delay by an emergency centre or station on grounds of nonpayment triggers the prohibition. An unpaid bill alone does not establish the reason. | `emergency_iff`, `emergency_unresolved` |
| 30(1) | The guidance to seek primary care first targets non-emergency patients receiving basic medical services. It gives no basis here for compulsory first visits or refusal of care. | `guidance_iff` |
| 35(1) | Primary providers receive hospital referrals and refer patients beyond their capacity to hospitals. First-contact guidance and onward referral can both apply. Referral review is separate. | `guidance_and_referral`, `referral_scope` |
| 32(2) | For surgery, special examination or special treatment, if no other law changes the procedure, health personnel turn to close relatives when disclosure to the patient is impossible or inappropriate. Both grounds must be ruled out to select the patient. | `kin_iff`, `patient_iff`, `defer_to_other_law` |
| 32(2) | The patient route checks timeliness, risks, alternatives, other required content and patient consent. The substitute route checks disclosure to and consent from the same close relative. Compliance stays open if no route is selected or inability to inform the patient conflicts with recorded timely disclosure or disclosure of risks or alternatives. | `patient_requirements`, `kin_requirements`, `no_selected_route` |
| 38(1) | Check name, organization and premises, resources and personnel, internal rules, independent civil liability and other statutory requirements. Even with all five met, filing alone fails where approval applies. The combined result for the five conditions remains available when the route is unresolved. | `opening_iff`, `procedure_pending` |
| 41(3) | Compare a non-profit provider established by social forces with a government provider under applicable rules for tax, subsidies, land, water, electricity, gas and heating. One disparity suffices. If all seven match and another policy differs, unresolved coverage of that policy leaves the result open. | `disparity_iff`, `unlisted_pending` |

Each assessment concerns one encounter or provider. Facts can be established, negated or unresolved. An unconfirmed or ineligible actor leaves the actor-specific assessment open. Where another law changes the consent procedure or its applicability remains uncertain, both routes stay open. Emergency status alone cannot resolve the separate inquiry under [Civil Code Article 1220](https://wjw.hubei.gov.cn/bmdt/ztzl/flzl/xfyf/twjd/202605/t20260522_5941865.shtml) into urgency, inability to obtain views and approval. The model does not decide whether immediate intervention is authorized.

For Article 38(1), each item is assessed as a whole. The applicable procedure comes from national rules. Conflicting evidence on the route is unresolved. No practice licence follows from the result. Item 4 ends with a full-width semicolon `；` in the official text and an ASCII `;` in the repository mirror. The quotation follows the official text.

Article 41 concerns policy treatment, not payment amounts. Existing work covers department leasing and contracting and non-profit distributions under Article 39, government provider cooperation under Article 40, and Articles 99 and 100. None is registered again.
