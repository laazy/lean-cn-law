-- 演示程序直接导入算例所需的模块，避免其他专题更新 CnLaw.lean 时也重新链接。
-- scripts/verify.py 仍单独编译根模块和全部源码，并审计所有公开定理。
import CnLaw.Kernel.Basic
import CnLaw.Kernel.Index
import CnLaw.Kernel.Organization
import CnLaw.Kernel.TemporalValidity

import CnLaw.Generated.SkeletonProofs

import CnLaw.Semantics.Administrative.AdministrativePenalty.Hearing
import CnLaw.Semantics.Administrative.AdministrativePenalty.LateSurcharge
import CnLaw.Semantics.Administrative.AdministrativePenalty.Limitation
import CnLaw.Semantics.Administrative.Enforcement.SubstitutePerformance
import CnLaw.Semantics.Administrative.Licensing.Intake
import CnLaw.Semantics.Administrative.PublicInstitutionPersonnel.Absence
import CnLaw.Semantics.Administrative.PublicInstitutionPersonnel.Assessment
import CnLaw.Semantics.Administrative.PublicInstitutionPersonnel.ContractUntilRetirement
import CnLaw.Semantics.Administrative.PublicInstitutionPersonnel.DisciplineAtRetirement
import CnLaw.Semantics.Administrative.PublicInstitutionPersonnel.DisciplinePay
import CnLaw.Semantics.Administrative.PublicInstitutionPersonnel.Probation
import CnLaw.Semantics.Administrative.PublicInstitutionPersonnel.SingleDiscipline
import CnLaw.Semantics.Administrative.Reconsideration.Hearing

import CnLaw.Semantics.CivilCommercial.Bankruptcy.BankruptcyPerformance
import CnLaw.Semantics.CivilCommercial.Bankruptcy.Basic
import CnLaw.Semantics.CivilCommercial.Bankruptcy.Compromise
import CnLaw.Semantics.CivilCommercial.Bankruptcy.CrossBorder
import CnLaw.Semantics.CivilCommercial.Bankruptcy.DischargeRemainder
import CnLaw.Semantics.CivilCommercial.Bankruptcy.PaymentAvoidance
import CnLaw.Semantics.CivilCommercial.Bankruptcy.Setoff
import CnLaw.Semantics.CivilCommercial.Bankruptcy.SupplementaryFiling
import CnLaw.Semantics.CivilCommercial.Bankruptcy.VoidActs
import CnLaw.Semantics.CivilCommercial.Bills.BillLimitationPeriods
import CnLaw.Semantics.CivilCommercial.Company.Absorption
import CnLaw.Semantics.CivilCommercial.Company.Assistance
import CnLaw.Semantics.CivilCommercial.Company.Basic
import CnLaw.Semantics.CivilCommercial.Company.CompanyAcceleratedCapital
import CnLaw.Semantics.CivilCommercial.Company.CompanyAcceleratedCapitalTiming
import CnLaw.Semantics.CivilCommercial.Company.CompanyContinuation
import CnLaw.Semantics.CivilCommercial.Company.CreditorNotice
import CnLaw.Semantics.CivilCommercial.Company.DissolutionSuit
import CnLaw.Semantics.CivilCommercial.Company.EmployeeRepresentativeDirector
import CnLaw.Semantics.CivilCommercial.Company.ForfeitureLifecycle
import CnLaw.Semantics.CivilCommercial.Company.LiquidationCommitteeDuties
import CnLaw.Semantics.CivilCommercial.Company.ResolutionRemedies
import CnLaw.Semantics.CivilCommercial.Company.UltraViresCorporateSurety
import CnLaw.Semantics.CivilCommercial.ConsumerProtection.FoodSafetyTenfold
import CnLaw.Semantics.CivilCommercial.ConsumerProtection.Fraud
import CnLaw.Semantics.CivilCommercial.ConsumerProtection.OnlineReturns
import CnLaw.Semantics.CivilCommercial.ConsumerProtection.PrepaidRefundEligibility
import CnLaw.Semantics.CivilCommercial.Contracts.AcceptanceLateChangeRules
import CnLaw.Semantics.CivilCommercial.Contracts.AssignmentRestriction
import CnLaw.Semantics.CivilCommercial.Contracts.BrokerJumpClause
import CnLaw.Semantics.CivilCommercial.Contracts.BrokerRemuneration
import CnLaw.Semantics.CivilCommercial.Contracts.CoOwnerTerminatePropertyMgmt
import CnLaw.Semantics.CivilCommercial.Contracts.CommissionDeposit
import CnLaw.Semantics.CivilCommercial.Contracts.CommissionPrice
import CnLaw.Semantics.CivilCommercial.Contracts.ConsignorInstructions
import CnLaw.Semantics.CivilCommercial.Contracts.ConstructionActualBuilderClaim
import CnLaw.Semantics.CivilCommercial.Contracts.ConstructionMortgagePriority
import CnLaw.Semantics.CivilCommercial.Contracts.ConstructionPricePriority
import CnLaw.Semantics.CivilCommercial.Contracts.ConstructionTerminationPrice
import CnLaw.Semantics.CivilCommercial.Contracts.ConsultingOutcome
import CnLaw.Semantics.CivilCommercial.Contracts.ContractorPaymentRetention
import CnLaw.Semantics.CivilCommercial.Contracts.CreditSupport
import CnLaw.Semantics.CivilCommercial.Contracts.CreditorRevocation
import CnLaw.Semantics.CivilCommercial.Contracts.CreditorSubrogation
import CnLaw.Semantics.CivilCommercial.Contracts.CustodyCollection
import CnLaw.Semantics.CivilCommercial.Contracts.CustodyTransfer
import CnLaw.Semantics.CivilCommercial.Contracts.DamageMitigationSplit
import CnLaw.Semantics.CivilCommercial.Contracts.DebtAllocation
import CnLaw.Semantics.CivilCommercial.Contracts.DebtAssignmentNotice
import CnLaw.Semantics.CivilCommercial.Contracts.Deposit
import CnLaw.Semantics.CivilCommercial.Contracts.DevelopmentSecret
import CnLaw.Semantics.CivilCommercial.Contracts.FirstPurchaseRightLease
import CnLaw.Semantics.CivilCommercial.Contracts.ForceMajeureExemption
import CnLaw.Semantics.CivilCommercial.Contracts.FormationTiming
import CnLaw.Semantics.CivilCommercial.Contracts.GiftDefect
import CnLaw.Semantics.CivilCommercial.Contracts.InsecurityDefense
import CnLaw.Semantics.CivilCommercial.Contracts.InstallmentRefund
import CnLaw.Semantics.CivilCommercial.Contracts.InstallmentSaleTermination
import CnLaw.Semantics.CivilCommercial.Contracts.JointPatent
import CnLaw.Semantics.CivilCommercial.Contracts.LeaseCasualty
import CnLaw.Semantics.CivilCommercial.Contracts.LeaseRepair
import CnLaw.Semantics.CivilCommercial.Contracts.LeaseTerms
import CnLaw.Semantics.CivilCommercial.Contracts.LiquidatedDamagesAdjustment
import CnLaw.Semantics.CivilCommercial.Contracts.LoanInterestStructure
import CnLaw.Semantics.CivilCommercial.Contracts.LoanRepaymentTerm
import CnLaw.Semantics.CivilCommercial.Contracts.LoanUseSupervision
import CnLaw.Semantics.CivilCommercial.Contracts.MandateAdvance
import CnLaw.Semantics.CivilCommercial.Contracts.MandateDirectBinding
import CnLaw.Semantics.CivilCommercial.Contracts.MandateTermination
import CnLaw.Semantics.CivilCommercial.Contracts.MultipleSales
import CnLaw.Semantics.CivilCommercial.Contracts.OfferWithdrawalPriority
import CnLaw.Semantics.CivilCommercial.Contracts.PartnershipRecourse
import CnLaw.Semantics.CivilCommercial.Contracts.PassengerDisruption
import CnLaw.Semantics.CivilCommercial.Contracts.PassengerLiability
import CnLaw.Semantics.CivilCommercial.Contracts.Payment
import CnLaw.Semantics.CivilCommercial.Contracts.PerformanceDeposit
import CnLaw.Semantics.CivilCommercial.Contracts.PowerInterruption
import CnLaw.Semantics.CivilCommercial.Contracts.PrivateLending
import CnLaw.Semantics.CivilCommercial.Contracts.PropertyFeeCollection
import CnLaw.Semantics.CivilCommercial.Contracts.RentArrearsTermination
import CnLaw.Semantics.CivilCommercial.Contracts.RetentionOfTitleSale
import CnLaw.Semantics.CivilCommercial.Contracts.RiskTransferDelivery
import CnLaw.Semantics.CivilCommercial.Contracts.RouteFreight
import CnLaw.Semantics.CivilCommercial.Contracts.SafePowerSupply
import CnLaw.Semantics.CivilCommercial.Contracts.Safekeeping
import CnLaw.Semantics.CivilCommercial.Contracts.SaleExcess
import CnLaw.Semantics.CivilCommercial.Contracts.SaleFruits
import CnLaw.Semantics.CivilCommercial.Contracts.SaleInspectionPeriod
import CnLaw.Semantics.CivilCommercial.Contracts.SalePaymentPlace
import CnLaw.Semantics.CivilCommercial.Contracts.SalePaymentTime
import CnLaw.Semantics.CivilCommercial.Contracts.SetoffDefences
import CnLaw.Semantics.CivilCommercial.Contracts.StatutoryDeposit
import CnLaw.Semantics.CivilCommercial.Contracts.StatutoryOffset
import CnLaw.Semantics.CivilCommercial.Contracts.SuretyshipContract
import CnLaw.Semantics.CivilCommercial.Contracts.TenantDeath
import CnLaw.Semantics.CivilCommercial.Contracts.Termination
import CnLaw.Semantics.CivilCommercial.Contracts.ThroughFreight
import CnLaw.Semantics.CivilCommercial.Contracts.TrialSaleRules
import CnLaw.Semantics.CivilCommercial.Contracts.UnforeseeableDamagesCap
import CnLaw.Semantics.CivilCommercial.Contracts.WarehousePickup
import CnLaw.Semantics.CivilCommercial.Contracts.WorkAssistance
import CnLaw.Semantics.CivilCommercial.Contracts.WorkChangeLoss
import CnLaw.Semantics.CivilCommercial.Contracts.WorkDeliveryFee
import CnLaw.Semantics.CivilCommercial.Family.AdoptionAgeGap
import CnLaw.Semantics.CivilCommercial.Family.ChildSupportRatio
import CnLaw.Semantics.CivilCommercial.Family.ConcealedIllnessMarriage
import CnLaw.Semantics.CivilCommercial.Family.CustodyAgePrinciples
import CnLaw.Semantics.CivilCommercial.Family.CustodySupportModification
import CnLaw.Semantics.CivilCommercial.Family.DivorceCoolingOff
import CnLaw.Semantics.CivilCommercial.Family.DivorceDamagesList
import CnLaw.Semantics.CivilCommercial.Family.DivorceEconomicAid
import CnLaw.Semantics.CivilCommercial.Family.DivorceEconomicCompensation
import CnLaw.Semantics.CivilCommercial.Family.DivorceLitigation
import CnLaw.Semantics.CivilCommercial.Family.DivorcePropertyDivision
import CnLaw.Semantics.CivilCommercial.Family.HiddenCommonPropertyPenalty
import CnLaw.Semantics.CivilCommercial.Family.MortgageRepayCompensation
import CnLaw.Semantics.CivilCommercial.Family.ParentalHomePurchase
import CnLaw.Semantics.CivilCommercial.Family.SpousalProperty
import CnLaw.Semantics.CivilCommercial.Family.VisitationRightEnforcement
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.ConditionsFabricated
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.DuressRevocableWindow
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.GoodSamaritanImmunity
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.LimitedCapacityRatification
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.PeriodEndDayAdjust
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.PrescriptionEnumLists
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.PrescriptionSpecialStart
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.PrescriptionSuspensionWindow
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.SelfDealingAgency
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.ShamContractHiddenAct
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.ThirdPartyFraudVoidable
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.UnauthorizedAgencyTriple
import CnLaw.Semantics.CivilCommercial.GeneralProvisions.VictimChoiceElection
import CnLaw.Semantics.CivilCommercial.Insurance.BeneficiaryShares
import CnLaw.Semantics.CivilCommercial.Insurance.Disclosure
import CnLaw.Semantics.CivilCommercial.Insurance.DoubleInsurance
import CnLaw.Semantics.CivilCommercial.Insurance.Subrogation
import CnLaw.Semantics.CivilCommercial.IntellectualProperty.EmploymentWork
import CnLaw.Semantics.CivilCommercial.IntellectualProperty.IpPunitiveDamages
import CnLaw.Semantics.CivilCommercial.IntellectualProperty.PatentInvalidation
import CnLaw.Semantics.CivilCommercial.IntellectualProperty.TrademarkPriorUse
import CnLaw.Semantics.CivilCommercial.JudicialInterpretations.TemporalEffect
import CnLaw.Semantics.CivilCommercial.NegotiableInstruments.BillActs
import CnLaw.Semantics.CivilCommercial.NegotiableInstruments.BillDates
import CnLaw.Semantics.CivilCommercial.NegotiableInstruments.BillRecourse
import CnLaw.Semantics.CivilCommercial.PersonalityRights.ReputationNewsDefense
import CnLaw.Semantics.CivilCommercial.Property.CoOwnershipPartition
import CnLaw.Semantics.CivilCommercial.Property.CoOwnershipPreemption
import CnLaw.Semantics.CivilCommercial.Property.CommonIncome
import CnLaw.Semantics.CivilCommercial.Property.LostPropertyAcquisition
import CnLaw.Semantics.CivilCommercial.Property.MixedJointGuarantee
import CnLaw.Semantics.CivilCommercial.Property.MortgagePriority
import CnLaw.Semantics.CivilCommercial.Property.MortgageProceeds
import CnLaw.Semantics.CivilCommercial.Property.MortgageTransfer
import CnLaw.Semantics.CivilCommercial.Property.ObjectionRemedies
import CnLaw.Semantics.CivilCommercial.Property.OwnersBallots
import CnLaw.Semantics.CivilCommercial.Property.OwnersVoting
import CnLaw.Semantics.CivilCommercial.Property.PurchaseMoneyPriority
import CnLaw.Semantics.CivilCommercial.Property.RegistryProtectionBonaFide
import CnLaw.Semantics.CivilCommercial.Property.SecurityLiquidationAndLimits
import CnLaw.Semantics.CivilCommercial.Property.SecurityPriority
import CnLaw.Semantics.CivilCommercial.Property.UsufructHabitationPossession
import CnLaw.Semantics.CivilCommercial.Succession.Basic
import CnLaw.Semantics.CivilCommercial.Succession.BequestSupportAgreement
import CnLaw.Semantics.CivilCommercial.Succession.EstateAdministrator
import CnLaw.Semantics.CivilCommercial.Succession.EstateDebts
import CnLaw.Semantics.CivilCommercial.Succession.EstatePartitionFirst
import CnLaw.Semantics.CivilCommercial.Succession.LegacyAcceptance
import CnLaw.Semantics.CivilCommercial.Succession.ReservedShareHeirs
import CnLaw.Semantics.CivilCommercial.Succession.TestamentaryBequestDiscretion
import CnLaw.Semantics.CivilCommercial.Succession.WillFormalityRequirements
import CnLaw.Semantics.CivilCommercial.Tort.AnimalLiabilityLadder
import CnLaw.Semantics.CivilCommercial.Tort.EcologicalPunitiveDamages
import CnLaw.Semantics.CivilCommercial.Tort.EcologicalTortConcurrent
import CnLaw.Semantics.CivilCommercial.Tort.EmployerLiabilityMatrix
import CnLaw.Semantics.CivilCommercial.Tort.EnvironmentalThreeImmunities
import CnLaw.Semantics.CivilCommercial.Tort.GuardianLiabilityStructure
import CnLaw.Semantics.CivilCommercial.Tort.HighAltitudeThrowingLayers
import CnLaw.Semantics.CivilCommercial.Tort.LiabilityBoundaries
import CnLaw.Semantics.CivilCommercial.Tort.MedicalDamageCompensation
import CnLaw.Semantics.CivilCommercial.Tort.MedicalThreeImmunities
import CnLaw.Semantics.CivilCommercial.Tort.MoralDamages
import CnLaw.Semantics.CivilCommercial.Tort.OnlineInfringeNoticeLoop
import CnLaw.Semantics.CivilCommercial.Tort.PersonalInjuryDamages
import CnLaw.Semantics.CivilCommercial.Tort.PersonalInjuryYears
import CnLaw.Semantics.CivilCommercial.Tort.ProductDefect
import CnLaw.Semantics.CivilCommercial.Tort.SchoolLiabilityDualTrack
import CnLaw.Semantics.CivilCommercial.Tort.TrafficCompensationOrder
import CnLaw.Semantics.CivilCommercial.Tort.TrafficPropertyCompulsory
import CnLaw.Semantics.CivilCommercial.Tort.TrafficRecovery
import CnLaw.Semantics.CivilCommercial.Trust.TrustEnforcement

import CnLaw.Semantics.Criminal.GeneralProvisions.Inchoate
import CnLaw.Semantics.Criminal.Sentencing.CommutationParole
import CnLaw.Semantics.Criminal.Sentencing.CriminalConfiscation
import CnLaw.Semantics.Criminal.Sentencing.FixedTermCombination
import CnLaw.Semantics.Criminal.Sentencing.Probation
import CnLaw.Semantics.Criminal.Sentencing.Recidivism
import CnLaw.Semantics.Criminal.Sentencing.SentenceMerge

import CnLaw.Semantics.Economic.Finance.DepositInsuranceCap
import CnLaw.Semantics.Economic.GovernmentProcurement.ProcurementPanel
import CnLaw.Semantics.Economic.MarketRegulation.AntimonopolyFines
import CnLaw.Semantics.Economic.MarketRegulation.AuctionCommission
import CnLaw.Semantics.Economic.MarketRegulation.ECommercePlatform
import CnLaw.Semantics.Economic.MarketRegulation.ExportControlFineJump
import CnLaw.Semantics.Economic.MarketRegulation.MarketDominance
import CnLaw.Semantics.Economic.MarketRegulation.ProcurementAdditions
import CnLaw.Semantics.Economic.MarketRegulation.ProcurementChallenge
import CnLaw.Semantics.Economic.MarketRegulation.ProcurementComplaint
import CnLaw.Semantics.Economic.MarketRegulation.ProcurementSameBrand
import CnLaw.Semantics.Economic.MarketRegulation.TenderAmounts
import CnLaw.Semantics.Economic.MarketRegulation.TenderComplaint
import CnLaw.Semantics.Economic.MarketRegulation.TenderConsortia
import CnLaw.Semantics.Economic.MarketRegulation.TenderOpening
import CnLaw.Semantics.Economic.MarketRegulation.TenderSecurityReturn
import CnLaw.Semantics.Economic.MarketRegulation.TourismRefund
import CnLaw.Semantics.Economic.PersonalInformation.AutomatedDecision
import CnLaw.Semantics.Economic.SmePayments.SmeComplaint
import CnLaw.Semantics.Economic.SmePayments.SmeFinancing
import CnLaw.Semantics.Economic.SmePayments.SmeInterest
import CnLaw.Semantics.Economic.SmePayments.SmePaymentBalance
import CnLaw.Semantics.Economic.SmePayments.SmePaymentTerms
import CnLaw.Semantics.Economic.Taxation.AnnualSettlementThreshold
import CnLaw.Semantics.Economic.Taxation.ComprehensiveIncomeReconciliation
import CnLaw.Semantics.Economic.Taxation.DeedTaxRateBand
import CnLaw.Semantics.Economic.Taxation.EarlyRetirementTax
import CnLaw.Semantics.Economic.Taxation.EnterpriseAnnuityDeduction
import CnLaw.Semantics.Economic.Taxation.IncomeTax
import CnLaw.Semantics.Economic.Taxation.IndividualIncomeTaxExempt
import CnLaw.Semantics.Economic.Taxation.LandAppreciationSuperRate
import CnLaw.Semantics.Economic.Taxation.PersonalPensionTax
import CnLaw.Semantics.Economic.Taxation.PropertyTaxRates
import CnLaw.Semantics.Economic.Taxation.RdSuperDeduction
import CnLaw.Semantics.Economic.Taxation.StampTaxSchedules
import CnLaw.Semantics.Economic.Taxation.TaxRecovery
import CnLaw.Semantics.Economic.Taxation.UrbanLandUseTaxBrackets
import CnLaw.Semantics.Economic.Taxation.UrbanMaintenanceTaxRates
import CnLaw.Semantics.Economic.Taxation.VehicleVesselTax

import CnLaw.Semantics.Procedural.AdministrativeLitigation.DirectFiling
import CnLaw.Semantics.Procedural.AdministrativeLitigation.Evidence
import CnLaw.Semantics.Procedural.Arbitration.AwardSetAside
import CnLaw.Semantics.Procedural.CivilProcedure.AdvanceExecution
import CnLaw.Semantics.Procedural.CivilProcedure.AppealPeriods
import CnLaw.Semantics.Procedural.CivilProcedure.AuctionDefault
import CnLaw.Semantics.Procedural.CivilProcedure.CourtFees
import CnLaw.Semantics.Procedural.CivilProcedure.CourtFeesPersonal
import CnLaw.Semantics.Procedural.CivilProcedure.CourtMediation
import CnLaw.Semantics.Procedural.CivilProcedure.ElectronicData
import CnLaw.Semantics.Procedural.CivilProcedure.EnforcementObjection
import CnLaw.Semantics.Procedural.CivilProcedure.EvidenceExchangeDeadline
import CnLaw.Semantics.Procedural.CivilProcedure.HousingConsumer
import CnLaw.Semantics.Procedural.CivilProcedure.LostBillNotice
import CnLaw.Semantics.Procedural.CivilProcedure.MediationConfirmationProcedure
import CnLaw.Semantics.Procedural.CivilProcedure.OnlineAuctionDeposit
import CnLaw.Semantics.Procedural.CivilProcedure.OnlineAuctionNotice
import CnLaw.Semantics.Procedural.CivilProcedure.OnlineAuctionPrice
import CnLaw.Semantics.Procedural.CivilProcedure.OnlineJudicialAuction
import CnLaw.Semantics.Procedural.CivilProcedure.PaymentOrderClaims
import CnLaw.Semantics.Procedural.CivilProcedure.Recusal
import CnLaw.Semantics.Procedural.CivilProcedure.RetrialApplicationWindow
import CnLaw.Semantics.Procedural.CivilProcedure.ServiceOfProcessPeriods
import CnLaw.Semantics.Procedural.CivilProcedure.SmallClaims
import CnLaw.Semantics.Procedural.CriminalProcedure.DefenseMeeting
import CnLaw.Semantics.Procedural.CriminalProcedure.Evidence
import CnLaw.Semantics.Procedural.CriminalProcedure.PleaSentencingReview
import CnLaw.Semantics.Procedural.Extradition.ExtraditionReview
import CnLaw.Semantics.Procedural.ForeignRelated.ForeignLawAscertainment
import CnLaw.Semantics.Procedural.LaborArbitration.AdvanceExecution
import CnLaw.Semantics.Procedural.LaborArbitration.Finality
import CnLaw.Semantics.Procedural.LaborArbitration.Limitation
import CnLaw.Semantics.Procedural.LaborArbitration.Panel
import CnLaw.Semantics.Procedural.LaborArbitration.Refusal
import CnLaw.Semantics.Procedural.LaborArbitration.SetAsideReview

import CnLaw.Semantics.Social.Employment.FirstStartupSubsidy
import CnLaw.Semantics.Social.Employment.HumanResourceServices
import CnLaw.Semantics.Social.Employment.PublicPost
import CnLaw.Semantics.Social.Employment.Subsidy
import CnLaw.Semantics.Social.Employment.Training
import CnLaw.Semantics.Social.Employment.TrainingSubsidy
import CnLaw.Semantics.Social.HousingProvidentFund.Relief
import CnLaw.Semantics.Social.HousingProvidentFund.Withdrawal
import CnLaw.Semantics.Social.LaborContract.AbortionLeaveDays
import CnLaw.Semantics.Social.LaborContract.AnnualLeave
import CnLaw.Semantics.Social.LaborContract.AnnualLeaveTransfer
import CnLaw.Semantics.Social.LaborContract.Basic
import CnLaw.Semantics.Social.LaborContract.BreastfeedingProtection
import CnLaw.Semantics.Social.LaborContract.DispatchContract
import CnLaw.Semantics.Social.LaborContract.DispatchDiagnosis
import CnLaw.Semantics.Social.LaborContract.DispatchInsurance
import CnLaw.Semantics.Social.LaborContract.DispatchMonthlyPay
import CnLaw.Semantics.Social.LaborContract.DispatchRatio
import CnLaw.Semantics.Social.LaborContract.LaborDispatchFine
import CnLaw.Semantics.Social.LaborContract.MaternityLeave
import CnLaw.Semantics.Social.LaborContract.MedicalLeave
import CnLaw.Semantics.Social.LaborContract.Noncompete
import CnLaw.Semantics.Social.LaborContract.NoncompeteCompensation
import CnLaw.Semantics.Social.LaborContract.Overtime
import CnLaw.Semantics.Social.LaborContract.OvertimeHoursCap
import CnLaw.Semantics.Social.LaborContract.Redispatch
import CnLaw.Semantics.Social.LaborContract.RetirementEngagement
import CnLaw.Semantics.Social.LaborDisputes.Basic
import CnLaw.Semantics.Social.LaborDisputes.CourtVenue
import CnLaw.Semantics.Social.LaborInspection.Investigation
import CnLaw.Semantics.Social.LaborInspection.Period
import CnLaw.Semantics.Social.MaternityInsurance.Deadline
import CnLaw.Semantics.Social.MedicalInsurance.Advance
import CnLaw.Semantics.Social.MedicalInsurance.Agreement
import CnLaw.Semantics.Social.MedicalInsurance.Designation
import CnLaw.Semantics.Social.MedicalInsurance.DesignationIntake
import CnLaw.Semantics.Social.MedicalInsurance.FundConsent
import CnLaw.Semantics.Social.MedicalInsurance.FundInvestigation
import CnLaw.Semantics.Social.MedicalInsurance.ProxyPurchase
import CnLaw.Semantics.Social.MedicalInsurance.ShanghaiCarePayment
import CnLaw.Semantics.Social.MedicalInsurance.ShanghaiLongTermCare
import CnLaw.Semantics.Social.Pension.AccountAbroad
import CnLaw.Semantics.Social.Pension.AnnuityAccountFee
import CnLaw.Semantics.Social.Pension.AnnuityFundRoles
import CnLaw.Semantics.Social.Pension.BasicPensionFees
import CnLaw.Semantics.Social.Pension.BeijingFlexiblePension
import CnLaw.Semantics.Social.Pension.BeijingPensionAdjustment2025
import CnLaw.Semantics.Social.Pension.BenefitLocation
import CnLaw.Semantics.Social.Pension.DisabilityAllowance
import CnLaw.Semantics.Social.Pension.EmployeePensionPaymentMonths
import CnLaw.Semantics.Social.Pension.EnterpriseAnnuity
import CnLaw.Semantics.Social.Pension.EnterpriseAnnuityAllocation
import CnLaw.Semantics.Social.Pension.EnterpriseAnnuityMakeup
import CnLaw.Semantics.Social.Pension.EnterpriseAnnuityTermination
import CnLaw.Semantics.Social.Pension.EnterpriseAnnuityWithdrawal
import CnLaw.Semantics.Social.Pension.FundReserves
import CnLaw.Semantics.Social.Pension.Futures
import CnLaw.Semantics.Social.Pension.NonWorkDeathSurvivorBenefits
import CnLaw.Semantics.Social.Pension.OccupationalAnnuity
import CnLaw.Semantics.Social.Pension.OccupationalAnnuityTransfer
import CnLaw.Semantics.Social.Pension.OverpaymentRecovery
import CnLaw.Semantics.Social.Pension.PensionFifteenYearThreshold
import CnLaw.Semantics.Social.Pension.PersonalPensionMedicalExpenses
import CnLaw.Semantics.Social.Pension.PersonalPensionOpening
import CnLaw.Semantics.Social.Pension.PersonalPensionRecontribution
import CnLaw.Semantics.Social.Pension.PersonalPensionTransfer
import CnLaw.Semantics.Social.Pension.PersonalPensionUnemployment
import CnLaw.Semantics.Social.Pension.ShanghaiCollectiveCredit
import CnLaw.Semantics.Social.Pension.ShanghaiPensionResumption
import CnLaw.Semantics.Social.Pension.ShanghaiResidentPensionDeath
import CnLaw.Semantics.Social.Pension.ShanghaiResidentPensionIncrease
import CnLaw.Semantics.Social.Pension.ShanghaiResidentPensionSubsidy
import CnLaw.Semantics.Social.Pension.ShanghaiResidentPensionTransfer
import CnLaw.Semantics.Social.Pension.ShanghaiTownPensionTransfer
import CnLaw.Semantics.Social.Pension.ShanghaiTransitionalPension
import CnLaw.Semantics.Social.Pension.SystemTransition
import CnLaw.Semantics.Social.SocialInsurance.Arrears
import CnLaw.Semantics.Social.SocialInsurance.BaseBounds
import CnLaw.Semantics.Social.SocialInsurance.BeijingFundReward
import CnLaw.Semantics.Social.SocialInsurance.ForeignWorkerRegistration
import CnLaw.Semantics.Social.SocialInsurance.FundFraud
import CnLaw.Semantics.Social.SocialInsurance.FundReportClock
import CnLaw.Semantics.Social.SocialInsurance.FuneralAllowanceChoice
import CnLaw.Semantics.Social.SocialInsurance.NssfAdmission
import CnLaw.Semantics.Social.SocialInsurance.Proof
import CnLaw.Semantics.Social.SocialInsurance.RecordTransfer
import CnLaw.Semantics.Social.SocialInsurance.Registration
import CnLaw.Semantics.Social.TradeUnions.Committee
import CnLaw.Semantics.Social.TradeUnions.Funds
import CnLaw.Semantics.Social.TradeUnions.PaymentOrder
import CnLaw.Semantics.Social.TradeUnions.Remedies
import CnLaw.Semantics.Social.TradeUnions.Transfer
import CnLaw.Semantics.Social.UnemploymentInsurance.BenefitDuration
import CnLaw.Semantics.Social.UnemploymentInsurance.ContributionRetention
import CnLaw.Semantics.Social.UnemploymentInsurance.MedicalInsurance
import CnLaw.Semantics.Social.WagePayment.AccountClosure
import CnLaw.Semantics.Social.WagePayment.BankGuarantee
import CnLaw.Semantics.Social.WagePayment.ConstructionWageAdvance
import CnLaw.Semantics.Social.WagePayment.Guarantee
import CnLaw.Semantics.Social.WagePayment.MigrantWageListing
import CnLaw.Semantics.Social.WagePayment.MigrantWageSuccession
import CnLaw.Semantics.Social.WagePayment.ShenzhenBonus
import CnLaw.Semantics.Social.WagePayment.ShenzhenRestPay
import CnLaw.Semantics.Social.WagePayment.ShenzhenSickPay
import CnLaw.Semantics.Social.WagePayment.ShenzhenStoppage
import CnLaw.Semantics.Social.WagePayment.ShenzhenWagePayment
import CnLaw.Semantics.Social.WagePayment.ShenzhenWageRecipient
import CnLaw.Semantics.Social.WagePayment.ShenzhenWitnessPay
import CnLaw.Semantics.Social.WorkInjury.DeathLumpSum
import CnLaw.Semantics.Social.WorkInjury.DependentChild
import CnLaw.Semantics.Social.WorkInjury.DisabilityAllowanceRates
import CnLaw.Semantics.Social.WorkInjury.FilingPeriod
import CnLaw.Semantics.Social.WorkInjury.FortyEightHours
import CnLaw.Semantics.Social.WorkInjury.GuangdongInjuryExit
import CnLaw.Semantics.Social.WorkInjury.IllegalEmploymentCompensation
import CnLaw.Semantics.Social.WorkInjury.Missing
import CnLaw.Semantics.Social.WorkInjury.Overseas
import CnLaw.Semantics.Social.WorkInjury.RetirementSupplement
import CnLaw.Semantics.Social.WorkInjury.Secondment
import CnLaw.Semantics.Social.WorkInjury.ThirdPartyRecognitionAndBenefits

open CnLaw
open CnLaw.Generated
open CnLaw.Semantics.LaborContract
open CnLaw.Semantics.AnnualLeave
open CnLaw.Semantics.IncomeTax
open CnLaw.Semantics.Succession
open CnLaw.Semantics.OwnersVoting
open CnLaw.Semantics.MortgagePriority
open CnLaw.Semantics.ContractDeposit
open CnLaw.Semantics.Bankruptcy
open CnLaw.Semantics.LaborDispute
open CnLaw.Semantics.CivilProcedureAndCompensation
open CnLaw.Semantics.CompanyLaw
open CnLaw.Semantics.PrivateLending
open CnLaw.Semantics.PensionBenefitLocation
  (abcClaim resolveBenefit temporaryOnlyExample movedHouseholdExample)

private def formatFen (fen : Nat) : String :=
  let yuan := fen / 100
  let cents := fen % 100
  let centStr := if cents < 10 then s!"0{cents}" else s!"{cents}"
  s!"{yuan}.{centStr} 元"

private def formatFrac (f : Frac) : String :=
  let g := Nat.gcd f.num f.den
  if g == 0 then s!"{f.num}/{f.den}" else s!"{f.num / g}/{f.den / g}"

/-- 五分之一分 = 千分之二元，保留三位小数，不截断不足一分的金额。 -/
private def formatFifthFen (amount : Nat) : String :=
  let mills := amount % 500 * 2
  let digits := if mills < 10 then s!"00{mills}" else if mills < 100 then s!"0{mills}" else s!"{mills}"
  s!"{amount / 500}.{digits} 元"

/-- 分母来自已证明正值的精确分配；仅在可整除时转成整数分。 -/
private def formatExactFen (num den : Nat) : String :=
  if num % den == 0 then formatFen (num / den)
  else
    let g := Nat.gcd num den
    s!"{num / g}/{den / g} 分"

private def showUnemploymentMedicalInsurance : IO Unit := do
  IO.println "领取失业保险金期间的职工医保（社会保险法第48条）"
  let premium := 40000
  let .employeeCoverageWithBenefits (some fund) personal :=
      CnLaw.Semantics.UnemploymentMedicalInsurance.assess (some true) (some premium)
    | throw (IO.userError "领金期间已核定医保费，应能确定缴费分担")
  IO.println s!"    - 参加职工基本医疗保险并享受基本医疗保险待遇。当月应缴 {formatFen premium}，失业保险基金支付 {formatFen fund}，个人缴纳 {formatFen personal}。"

open CnLaw.Semantics.EmployeePensionPaymentMonths in
private def showEmployeePensionPaymentMonths : IO Unit := do
  IO.println "国发〔2005〕38号第六部分及附件：职工个人账户养老金月标准"
  for years in [60, 62] do
    let some r := monthlyStandard (some (.wholeYears years)) (some 13_900_000)
      | throw (IO.userError "职工个人账户养老金算例应命中计发月数表")
    IO.println s!"    - 账户储存额 139,000 元，已核定 {years} 周岁：计发月数 {r.paymentMonths}，月标准 {formatExactFen r.balanceFen r.paymentMonths}。"

open CnLaw.Semantics.LaborDispatchFine in
private def showDispatchFine : IO Unit := do
  IO.println "《劳动合同法》第92条第1款，未经许可擅自经营劳务派遣，适用通常罚则且无应退赔款项"
  for g in [0, 1, 100, 999_999, 1_000_000, 1_000_001] do
    let description ← match assess .confirmed (some g) with
      | .assessed (.discretionary cap) => pure s!"可不罚，罚款上限 {formatFen cap}"
      | .assessed (.fineAndConfiscation lo hi confiscation) =>
        pure s!"罚款 {formatFen lo} 至 {formatFen hi}，另没收 {formatFen confiscation}"
      | _ => throw (IO.userError "已核定的派遣算例缺少罚款幅度")
    IO.println s!"    - 违法所得 {formatFen g}，{description}"

open CnLaw.Semantics.DispatchMonthlyPay in
private def showDispatchPay : IO Unit := do
  let some [some first, some second] := checkMonths [confirmed 250000 240000, confirmed 250000 260000]
    | throw (IO.userError "派遣退回整月算例未能核算")
  IO.println "《劳务派遣暂行规定》第12条第2款：退回后合同存续、整月无工作"
  IO.println s!"    - 每月标准 2500 元，分月实付 2400、2600 元，首月差额 {formatFen first}，次月差额 {formatFen second}"

open CnLaw.Semantics.DispatchDiagnosis in
private def showDispatchDiagnosis : IO Unit := do
  let expected : Report := ⟨false, [.workplaceTest], [], []⟩
  unless assess true .diagnosis fourItems == some expected do
    throw <| IO.userError "职业病诊断材料分工核验失败"
  IO.println "《劳务派遣暂行规定》第10条第2款：派遣单位已交齐其他材料，用工单位仅缺工作场所职业病危害因素检测结果。"

open CnLaw.Semantics.LaborDispatchContract in
private def showDispatchContract : IO Unit := do
  for months in [24, 23] do
    let result := assess (.covered .ordinary (.writtenFixed months)) 6
    let label := match result with
      | .meets => "满足"
      | .tooShort => "不足两年"
      | other => reprStr other
    IO.println s!"《劳务派遣暂行规定》第5条：派遣任务6个月，书面固定期限劳动合同{months}个月，{label}"

open CnLaw.Semantics.LaborDispatchInsurance in
private def showDispatchInsurance : IO Unit := do
  IO.println "《劳务派遣暂行规定》第18、19条：甲市向乙市跨地区派遣"
  for (branch, fact) in [(LocalBranch.absent, "未设"), (.established, "已设"), (.unknown, "待核")] do
    let .enrollAndPayUnderLocalRules city handler := assess (.crossRegional "乙市") branch
      | throw (IO.userError "跨地区派遣应确定参保地")
    let who := match handler with
      | .localBranch => "当地分支机构办理"
      | .hostForDispatchAgency => "用工单位代派遣单位办理"
      | .pending => "经办主体待核"
    IO.println s!"    - 当地分支机构{fact}：在{city}参保，按{city}规定缴费，{who}"

open CnLaw.Semantics.LaborRedispatch in
private def showRedispatch : IO Unit := do
  let describe := fun (result : Outcome) => match result with
    | .outsideArt15 => "不适用第15条"
    | .agencyMayTerminate => "派遣单位可以据此解除"
    | .agencyMayNotTerminate => "派遣单位不得据此解除"
    | .workerRequestException => "适用第二款但书"
  let checkPay := payOnly ⟨600000, by decide⟩
  IO.println "《劳务派遣暂行规定》第15条：依第12条合法退回后拒绝重新派遣，原月薪6000元，其他条件不变"
  IO.println s!"    - 劳动者未提出解除，降至5999元：{describe (checkPay ⟨599900, by decide⟩ false)}；维持6000元：{describe (checkPay ⟨600000, by decide⟩ false)}；提高至6000.01元：{describe (checkPay ⟨600001, by decide⟩ false)}"
  IO.println s!"    - 降至5999元且劳动者提出解除：{describe (checkPay ⟨599900, by decide⟩ true)}"

open CnLaw.Semantics.LaborDispatchRatio in
private def showDispatchRatio : IO Unit := do
  let atCap : Counts := ⟨90, 10, 0, 0⟩
  let describe := fun (result : CnLaw.Semantics.LaborDispatchRatio.Result) => match result with
    | .withinCap r => s!"{r.numerator}/{r.denominator} 未超限"
    | .aboveCap r => s!"{r.numerator}/{r.denominator} 超限"
    | .exempt _ => "比例限制不适用"
    | .noWorkforce => "用工总量为零，不计算比例"
    | .requiresReview => "待核定"
    | .outsideModel => "不在模型范围内"
  let ordinary := fun c => describe (assess .ordinary (some c))
  IO.println "《劳务派遣暂行规定》第4、25、27条：同一已核定用工单位的比例"
  IO.println s!"    - 90名直签加10名派遣：{ordinary atCap}；另增1名派遣：{ordinary { atCap with declaredDispatch := 11 }}"
  IO.println s!"    - 另有1名真正外包人员：{ordinary { atCap with genuineOutsourcing := 1 }}；如果查明实为派遣：{ordinary { atCap with confirmedAsDispatch := 1 }}"
  IO.println s!"    - 已核定为外国企业常驻代表机构的派遣使用：{describe (assess (.exempt .foreignEnterpriseResidentRepresentativeOffice) none)}"

private def showLaborDispatch : IO Unit := do
  showDispatchFine
  showDispatchContract
  showDispatchRatio
  showDispatchPay
  showDispatchDiagnosis
  showDispatchInsurance
  showRedispatch

open CnLaw.Semantics.LaborOvertime in
private def showLaborOvertime : IO Unit := do
  let base : Nat := 1740000
  let hourly := hourlyBaseFen base
  let pay := fun kind rest =>
    match minimumFen base 120 kind rest with
    | some amount => formatExactFen amount.num amount.den
    | none => "待核定"
  IO.println "《劳动法》第44条：标准工时下补休只替代休息日加班报酬"
  IO.println s!"    - 月工资基数 {formatFen base}，按 21.75 天、每日 8 小时折合 {formatExactFen hourly.num hourly.den}/小时"
  IO.println s!"    - 加班 2 小时并安排补休（休息日补休已核定符合条件）：延长工作时间最低 {pay .extendedWorkday .qualifying}，休息日第 44 条加班费 {pay .restDay .qualifying}，法定休假日最低 {pay .statutoryHoliday .qualifying}"
  IO.println s!"    - 如休息日不能安排补休：最低 {pay .restDay .cannotArrange}"

open CnLaw.Semantics.LaborAdvanceExecution in
private def showAdvanceExecution : IO Unit := do
  let f := wageExample
  if let .listed _ amount := f.claim then
    IO.println s!"    - 调解仲裁法第44条：追索工资 {formatFen amount.val}，劳动者已申请，权利义务明确，不先予执行将严重影响其生活"
    IO.println s!"      可裁决先予执行：{mayOrder f}，劳动者可不提供担保：{workerMayOmitSecurity f.application}"

private def showPersonalPension : IO Unit := do
  IO.println "个人养老金医保费用领取事由（人社部发〔2025〕39号第一条第（四）项，金额单位：分）"
  let pensionCase (covered outside : Nat) :=
    CnLaw.Semantics.PersonalPensionMedicalExpenses.exampleClaim covered outside
  let assessMedical := CnLaw.Semantics.PersonalPensionMedicalExpenses.assess
  let describeMedical : CnLaw.Semantics.PersonalPensionMedicalExpenses.Outcome → String
    | .needsReview => "待核"
    | .notInForce => "通知尚未实施"
    | .notTriggered => "本项未触发"
    | .triggered => "本项触发"
  for (covered, outside) in [(4_000_000, 0), (4_000_001, 0), (3_999_999, 2)] do
    IO.println s!"    - 基准 4000000，目录内自付 {covered}、目录外 {outside}：{describeMedical (assessMedical (pensionCase covered outside))}"
  IO.println s!"    - 省级收入基准缺失：{describeMedical (assessMedical { pensionCase 4_000_001 0 with income := none })}"
  IO.println ""
  IO.println "个人养老金领取条件（人社部发〔2025〕39号第一条第（五）项）"
  for (extra, months) in [(true, 5), (false, 4)] do
    let history := CnLaw.Semantics.PersonalPensionUnemployment.exampleHistory extra
    let outcome := CnLaw.Semantics.PersonalPensionUnemployment.assess
      CnLaw.Semantics.PersonalPensionUnemployment.effectiveDay (some history)
    IO.println s!"    - 两年内间断领失业保险金 7 + {months} 个月，本项达标：{decide (outcome = .triggered)}"
  IO.println ""

open CnLaw.Semantics.LaborArbitrationFinality in
private def showArbitrationFinality : IO Unit := do
  let minimum := 200_000
  let wages : AwardItem := ⟨.laborRemuneration, 2_400_000⟩
  let compensation : AwardItem := ⟨.economicCompensation, 1_800_000⟩
  let showCheck := fun (result : Option Bool) => match result with
    | some true => "满足"
    | some false => "不满足"
    | none => "输入无效"
  IO.println s!"    - 调解仲裁法第47条第（一）项：月最低工资 {formatFen minimum}，单项门槛 {formatFen (thresholdFen minimum)}"
  IO.println s!"      工资 {formatFen wages.awardedFen}、经济补偿 {formatFen compensation.awardedFen}，合计 {formatFen (wages.awardedFen + compensation.awardedFen)}，全项终局金额条件：{showCheck (allItemsWithinCap minimum [wages, compensation])}"
  for extra in [1, 100] do
    let above := { wages with awardedFen := wages.awardedFen + extra }
    IO.println s!"      工资增至 {formatFen above.awardedFen}，该项金额条件：{showCheck (itemWithinCap minimum above)}；经济补偿项仍{showCheck (itemWithinCap minimum compensation)}"

open CnLaw.Semantics.ConstructionWageAdvance in
private def showConstructionWageAdvance : IO Unit := do
  let wages := some 10_000_000
  IO.println "《保障农民工工资支付条例》第29条第2款、第30条第3款（欠薪100,000元）"
  for balance in [6_000_000, 12_000_000] do
    let .advance due uncovered := assessArt29 (some true) wages (some balance)
      | throw (IO.userError "已核定的建设单位垫付算例应可计算")
    IO.println s!"    - 未按约及时拨款导致欠薪，未结清工程款 {formatFen balance}：应垫 {formatFen due}，足额垫付后仍未覆盖 {formatFen uncovered}"
  let .clearThenSeekRecourse due := assessArt30 (some true) wages
    | throw (IO.userError "已核定的分包欠薪算例应可计算")
  IO.println s!"    - 如查明为分包单位拖欠其招用的农民工工资：总包先行清偿 {formatFen due}，再依法追偿。"

private def showWorkInjuryExamples : IO Unit := do
  let .mayAgreeOnCompensation .originalEmployer .borrowerCoversCosts :=
      CnLaw.Semantics.WorkInjurySecondment.assess .established .established .borrowerCoversCosts
    | throw (IO.userError "借调单位负担费用的约定不改变工伤保险责任主体")
  IO.println "    - 工伤保险条例第43条第3款：甲的职工借调至乙期间受到工伤事故伤害，约定乙负担费用，仍由甲承担工伤保险责任。"

open CnLaw.Semantics.MedicalLeave in
private def showMedicalLeave : IO Unit := do
  let audit := assess (some true) (some exampleService) (some exampleWindow)
  let some before := audit (some (exampleSpans.take 1))
    | throw (IO.userError "首次病休算例应可核定")
  let some after := audit (some exampleSpans)
    | throw (IO.userError "分段病休累计算例应可核定")
  IO.println "《企业职工患病或非因工负伤医疗期规定》第3、4条：实际工龄8年，本单位工龄2年"
  IO.println s!"    - 医疗期{after.band.quotaMonths}个月，观察窗口{after.band.windowMonths}个月。"
  IO.println s!"    - 首次病休{before.creditedUnits}个月，返岗后再休{after.creditedUnits - before.creditedUnits}个月，累计{after.creditedUnits}个月，医疗期额度已用满：{after.exhausted}"

private def showShanghaiResidentPension : IO Unit := do
  IO.println "上海城乡居民基本养老保险缴费补贴（沪人社规〔2024〕4号第四部分、5号第一部分）"
  let p := CnLaw.Semantics.ShanghaiResidentPensionSubsidy.examplePayment
  let subsidy := CnLaw.Semantics.ShanghaiResidentPensionSubsidy.subsidyFen
  let some annual := subsidy p | throw (IO.userError "正常按年缴费算例应命中有效档次")
  let some arrears := subsidy { p with kind := .missedYearArrears }
    | throw (IO.userError "补缴中断年度算例应返回补贴金额")
  IO.println s!"    - 同为 {formatFen p.contributionFen} 档：正常按年缴费补贴 {formatFen annual}，补缴中断年度补贴 {formatFen arrears}。"

  let some credit := CnLaw.Semantics.ShanghaiTownPensionTransfer.combine
      CnLaw.Semantics.ShanghaiTownPensionTransfer.exampleRecord
    | throw (IO.userError "原镇保转入城乡居保算例应合并缴费期")
  IO.println s!"上海原镇保转入城乡居保（沪人社规〔2024〕4号十（二））：到龄后依申请办妥，8 年与 7 年不重叠，合计 {credit.residentMonths} 个月，原镇保养老统筹基金转移 {formatFen credit.townPoolTransferFen}。"

open CnLaw.Semantics.ShanghaiTransitionalPension in
private def showShanghaiTransitionalPension : IO Unit := do
  let .assessed pension := assess exampleClaim
    | throw (IO.userError "上海企业职工过渡性养老金验收例应得到计发结果")
  IO.println s!"    - 上海企业职工过渡性养老金：视同缴费年限段 {formatExactFen pension.deemedNum unitsPerFen}，虚账实记段 {formatExactFen pension.bookedNum unitsPerFen}，合计 {formatExactFen pension.totalNum unitsPerFen}，见分进角后 {formatFen pension.payableFen}/月。"

open CnLaw.Semantics.BreastfeedingProtection in
private def showBreastfeedingProtection : IO Unit := do
  let describe := fun (result : Assessment) => match result with
    | .requiresReview true => "哺乳时间待核；禁止延长劳动时间和安排夜班"
    | .requiresReview false => "待核"
    | .notApplicable => "第9条保护未触发"
    | .applies duties =>
      s!"每天劳动时间内安排{duties.breastfeedingHoursWithinWorkday}小时；" ++
      s!"禁止延长劳动时间={duties.prohibitsExtendedWorkingTime}，禁止安排夜班={duties.prohibitsNightWork}"
  IO.println "《女职工劳动保护特别规定》第9条"
  IO.println s!"    - 哺乳10个月双胞胎：{describe (assess (some true) (some [10, 10]) (some true))}"
  IO.println s!"    - 哺乳10个月单胎：{describe (assess (some true) (some [10]) (some false))}"
  IO.println s!"    - 哺乳恰满1周岁单胎：{describe (assess (some true) (some [12]) (some false))}"
  IO.println s!"    - 婴儿年龄或哺乳事实缺失：{describe (assess (some true) none (some false))}"
  IO.println s!"    - 已知哺乳两名10个月婴儿，未确认同次多胞胎生育：{describe (assess (some true) (some [10, 10]) none)}"
  IO.println s!"    - 已确认哺乳0和11个月的两名婴儿，均为单胎：{describe (assess (some true) (some [0, 11]) (some false))}"

open CnLaw.Semantics.FuneralAllowanceChoice in
private def showFuneralChoice : IO Unit := do
  IO.println "《社会保险法》第49条第2款（三项资格均已核定）"
  let options : List (String × Scheme) :=
    [("基本养老", .pension), ("工伤", .workInjury), ("失业", .unemployment)]
  for (label, scheme) in options do
    let some fen := selectedFen exampleFen (assess (some inScope) (single scheme))
      | throw (IO.userError "丧葬补助金单选应通过")
    IO.println s!"    - 单选{label}保险丧葬补助金：{formatFen fen}"

private def showWorkInjuryInsurance : IO Unit := do
  let allowance := 500_000
  for pension in [420_000, 500_000, 550_000] do
    let .applies payment := CnLaw.Semantics.WorkInjuryRetirementSupplement.assess
        ⟨some .one, some true, some allowance, some pension⟩
      | throw (IO.userError "已核实工伤伤残等级和退休待遇的算例应适用第三十五条第（三）项")
    IO.println s!"    - 工伤保险条例第35条第（三）项：原月伤残津贴 {formatFen allowance}，月基本养老金 {formatFen payment.basicPensionFen}。原津贴停发后支付 {formatFen payment.continuingAllowanceFen}，基金补差 {formatFen payment.fundSupplementFen}，合计 {formatFen payment.totalFen}。"
  let .notSuspended := CnLaw.Semantics.WorkInjuryOverseas.assess
      ⟨some true, none, .unable, 18⟩
    | throw (IO.userError "派遣出境工作且不能参加当地工伤保险时，国内关系应不中止")
  IO.println "    - 工伤保险条例第44条：派遣出境工作18个月，依法不能参加当地工伤保险，国内工伤保险关系不中止。"

private def showAnnuityRules : IO Unit := do
  let allocationResult := fun highest =>
    match CnLaw.Semantics.EnterpriseAnnuityAllocation.check (some ⟨10, 1000000, highest⟩) with
    | some true => "合规"
    | some false => "超限"
    | none => "待核"
  IO.println s!"    - 企业年金第18条五倍上限：10人当期企业缴费入账合计10,000元，最高5,000元时{allocationResult 500000}，最高5,000.01元时{allocationResult 500001}。"
  let fund := CnLaw.Semantics.AnnuityFundRoles.examplePlan
  IO.println s!"    - 企业年金基金管理办法第5–6条（托管人3，投资管理人4、3）：数量通过={CnLaw.Semantics.AnnuityFundRoles.counts fund}，机构冲突={CnLaw.Semantics.AnnuityFundRoles.conflict fund}"

  let feeCap := CnLaw.Semantics.AnnuityAccountFee.ceilingFen 100 12
  IO.println s!"    - 企业年金基金管理办法第56条：100个普通账户各12个月，管理费合计上限{feeCap / 100}元。独立核验每户每月。"

  let averages : CnLaw.Semantics.EnterpriseAnnuityDeduction.Wages := ⟨1000000, 4000000, by decide⟩
  let parts := CnLaw.Semantics.EnterpriseAnnuityDeduction.split averages 160000
  IO.println s!"企业年金个人缴费 1600 元，计税基数 {CnLaw.Semantics.EnterpriseAnnuityDeduction.base averages} 分，暂扣除 {parts.deductible25}/25 分，并入工资薪金 {parts.wages25}/25 分"
  let excess := CnLaw.Semantics.EnterpriseAnnuityMakeup.check (some ⟨24, 2400000⟩) ⟨24, 2500000⟩
  IO.println s!"    - 企业年金办法第16条补缴超限值（月、分）：{repr excess}"


private def showSocialInsuranceExamples : IO Unit := do
  showFuneralChoice
  IO.println "《企业职工基本养老保险遗属待遇暂行办法》第4–6条（在职、因病或非因工死亡）"
  for months in [59, 60] do
    let c := CnLaw.Semantics.NonWorkDeathSurvivorBenefits.thresholdExample months
    let some award := CnLaw.Semantics.NonWorkDeathSurvivorBenefits.assess c
      | throw (IO.userError "已核实非因工死亡遗属待遇算例应得到结果")
    IO.println s!"    - 月基数4,000元，个人累计缴费12,000元，缴费{months}个月：名义合计 {formatExactFen award.nominalTotalNumerator 12}，核验合计 {formatExactFen award.payableTotalNumerator 12}"
  IO.println "个人养老金跨行换户（人社部发〔2022〕70号）：当年已缴9,000元，平台报告剩余3,000元"
  for yuan in [3000, 3001] do
    let result := CnLaw.Semantics.PersonalPensionTransfer.assess
      (some true) (some 900_000) (some 300_000) (some (yuan * 100))
    let label := match result with
      | some (.accepted left) => s!"可受理，剩余{left}分"
      | some .warnAndReject => "提示并拒收"
      | none => "待核"
    IO.println s!"    - 新户拟缴{yuan}元：{label}"
  showPersonalPension
  showAdvanceExecution
  showArbitrationFinality
  showConstructionWageAdvance
  showWorkInjuryExamples
  showWorkInjuryInsurance
  for month in [202611, 202612, 202701, 202702] do
    let result := CnLaw.Semantics.WorkInjuryMissing.assess
      ⟨some .accidentOnDutyTrip, some 20261130, some month, some .stillMissing,
       some true, some true⟩
    let description ← match result with
      | .missing .continueWages _ => pure "照发工资"
      | .missing (.stopWages (some true)) .mayAdvanceHalf =>
        pure "停发工资，基金按月支付供养亲属抚恤金，生活困难可预支一次性工亡补助金的50%"
      | _ => throw (IO.userError "工伤保险条例第41条跨年算例未得到预期待遇")
    IO.println s!"    - 2026年11月30日因工外出发生事故下落不明，{month} 月份{description}。"

private def showCivilDemos : IO Unit := do
  CnLaw.Semantics.StatutoryOffset.demoOutput
  CnLaw.Semantics.SetoffDefences.demoOutput
  CnLaw.Semantics.DebtAssignmentNotice.demoOutput
  CnLaw.Semantics.ThirdPartyFraudVoidable.demoOutput
  CnLaw.Semantics.ContractFormationTiming.demoOutput
  CnLaw.Semantics.OfferWithdrawalPriority.demoOutput
  CnLaw.Semantics.ShamContractHiddenAct.demoOutput
  CnLaw.Semantics.DuressRevocableWindow.demoOutput
  CnLaw.Semantics.ConditionsFabricated.demoOutput
  CnLaw.Semantics.LimitedCapacityRatification.demoOutput
  CnLaw.Semantics.UnauthorizedAgencyTriple.demoOutput
  CnLaw.Semantics.SelfDealingAgency.demoOutput
  CnLaw.Semantics.DamageMitigationSplit.demoOutput

open CnLaw.Semantics.ProcurementPanel in
private def showProcurementPanel : IO Unit := do
  let scope : Scope := .confirmed .inquiryForGoods
  let display := fun (threshold : Threshold) (counts : Counts) =>
    match assess scope (some threshold) (some counts) with
    | .checked checks =>
      s!"人数达标 {checks.meetsMinimum}，总数为单数 {checks.odd}，比例达标 {checks.meetsExpertRatio}"
    | result => reprStr result
  IO.println "《政府采购法》第38、40条及财政部令第74号第7条：普通货物询价小组席位"
  IO.println s!"    - 3 人含 2 名专家，一般档：{display .below ⟨3, 2, 1⟩}，提高档：{display .reached ⟨3, 2, 1⟩}"
  IO.println s!"    - 提高档 5 人含 3 名专家：{display .reached ⟨5, 3, 2⟩}，含 4 名：{display .reached ⟨5, 4, 1⟩}"
  IO.println s!"    - 提高档 6 人含 4 名专家：{display .reached ⟨6, 4, 2⟩}"

private def showMaternityLeave : IO Unit := do
  let some total := CnLaw.Semantics.MaternityLeave.totalDays 2 true
    | throw (IO.userError "难产双胞胎应能计算产假总天数")
  let some remaining := CnLaw.Semantics.MaternityLeave.remainingDays 2 true 15
    | throw (IO.userError "产前休满15天应能计算剩余天数")
  IO.println s!"    - 《女职工劳动保护特别规定》第7条第1款：难产双胞胎共{total}天，产前已休15天后剩余{remaining}天。"

private def showNoncompete : IO Unit := do
  let result := CnLaw.Semantics.LaborNoncompete.support ⟨12, ⟨false, false⟩, ⟨false, false⟩⟩ ⟨true, false⟩ false
  unless result == .nonEffect do
    throw (IO.userError "劳动争议解释（二）第十三条第一款算例未通过")
  IO.println "劳动争议解释（二）第十三条：约定竞业限制 12 个月，两类保密事项均未知悉、未接触，支持劳动者确认条款不生效的请求。"
  -- 另案演示已履行竞业限制的补偿差额。

private def showPersonalPensionRecontribution : IO Unit := do
  IO.println "个人养老金再缴费（人社部发〔2025〕39号第四条）"
  let pensionStep := CnLaw.Semantics.PersonalPensionRecontribution.step
  let afterPayment := pensionStep (.receiving (.other .minimumLivingAllowance)) (.contribution 100_000)
  let .saving := afterPayment | throw (IO.userError "低保领取后再缴费应恢复缴存")
  let .saving := pensionStep afterPayment (.review .noGround)
    | throw (IO.userError "无当前事由不得恢复领取")
  IO.println "    - 低保领取后退出低保，再缴1,000元，恢复缴存。无其他事由，不能沿用原资格。"

open CnLaw.Semantics.SocialRegistration in
private def showSocialRegistration : IO Unit := do
  let r := Request.employerCancellation ⟨0, 0, 10000⟩
  IO.println s!"    - 社会保险经办条例第10条，仅余罚款100元，第10/11个工作日办结 {repr (check r (.completed 10))} / {repr (check r (.completed 11))}"

open CnLaw.Semantics.MigrantWageSuccession in
private def showWageSuccession : IO Unit := do
  let wages := some 3_000_000
  let .clearBefore due := assess wages (some false) (some true)
    | throw (IO.userError "仅口头约定不能适用第21条例外")
  let .successorMayClear permitted := assess wages (some true) (some true)
    | throw (IO.userError "书面协商一致且承继权利义务时应允许承继单位清偿")
  IO.println "《保障农民工工资支付条例》第21条（已核实新公司承继权利和义务）"
  IO.println s!"    - 仅口头约定，应在合并或分立前清偿 {formatFen due}。与农民工书面协商一致时，可由承继单位清偿 {formatFen permitted}。"

private def showOccupationalAnnuityTransfer : IO Unit := do
  IO.println "《机关事业单位职业年金办法》第8条：事业单位工作人员调入企业"
  let route := CnLaw.Semantics.OccupationalAnnuityTransfer.route
  let some (.transfer .enterprise moved) := route (some (.newEmployerWithPlan .enterprise)) 8_000_000
    | throw (IO.userError "已建企业年金算例应随同转移")
  let some (.retainWithOriginal kept) := route (some .newEmployerWithoutPlan) 8_000_000
    | throw (IO.userError "两种年金均未实行算例应由原管理机构继续管理运营")
  IO.println s!"    - 已建企业年金：{formatFen moved}随同转移。两种年金均未实行：{formatFen kept}由原管理机构继续管理运营。"

private def showWageAccountClosure : IO Unit := do
  let applyAfter := fun days => CnLaw.Semantics.WageAccountClosure.mayApply ⟨true, 0, days⟩
  IO.println s!"《保障农民工工资支付条例》第27条第2款 完工无欠薪，公示29日/30日达到申请门槛 {applyAfter 29} / {applyAfter 30}"
  IO.println s!"    撤销办结时余额1分的归属 {repr (CnLaw.Semantics.WageAccountClosure.balanceOnClosure true 1)}"

private def showShanghaiResidentPensionIncrease : IO Unit := do
  IO.println "上海城乡居民基础养老金月增额（沪府规〔2023〕18号第十三条）"
  for age in [79, 80] do
    let facts := CnLaw.Semantics.ShanghaiResidentPensionIncrease.sample age
    let some amount := CnLaw.Semantics.ShanghaiResidentPensionIncrease.monthlyFen facts
      | throw (IO.userError "领取人算例应在办法适用范围内")
    IO.println s!"    - 缴费 {facts.years} 整年，{age} 周岁，月增 {formatFen amount}。"

private def showWageBankGuarantee : IO Unit := do
  let gap := CnLaw.Semantics.WageBankGuarantee.assess .applicable 20000000 20000000 18 12
  IO.println s!"工资保证金银行保函（应存及担保各20万元，合同18个月，保函12个月）缺口：{repr gap}"

private def showShenzhenStoppage : IO Unit := do
  let stoppage := CnLaw.Semantics.ShenzhenStoppage.rule true true false false 31
  let some allowance := CnLaw.Semantics.ShenzhenStoppage.monthlyFloor 250000
    | throw (IO.userError "月最低工资为正，应有生活费下限")
  unless stoppage 30 .unassigned == some .normalHours &&
      stoppage 31 .unassigned == some .livingAllowance do
    throw (IO.userError "深圳停工第30日与第31日的支付规则不符")
  IO.println s!"《深圳市员工工资支付条例》第28条：31日周期未安排工作，第30日按正常工作时间付薪，第31日起适用生活费。假设月最低工资2500元，完整适用月下限为{formatFen allowance}。"

private def showEnterpriseAnnuityTermination : IO Unit := do
  let stillPossible := CnLaw.Semantics.EnterpriseAnnuity.Termination.terminates
    ⟨false, .occurredWithoutCausingImpossibility, false, false⟩
  let floodReport := CnLaw.Semantics.EnterpriseAnnuity.Termination.flood .causedImpossibility
  IO.println s!"    - 企业年金第12–13条：洪灾后仍能履行且无其他事由，是否终止？{stillPossible}。若因此终止且已通知受托人，第10日、11日首次报告是否逾期？{(floodReport 10).reporting == .late}、{(floodReport 11).reporting == .late}。"

private def showShanghaiCollectiveCredit : IO Unit := do
  let sample := CnLaw.Semantics.ShanghaiCollectiveCredit.hypothetical
  let credit := CnLaw.Semantics.ShanghaiCollectiveCredit.credit sample
  let .credited increase := credit 500_000 true | throw (IO.userError "等额补助应全额入账")
  let .overLimit := credit 500_100 true | throw (IO.userError "超过最高档应提示超限")
  IO.println s!"    - 沪府规〔2023〕18号第七、十条：假设最高档5000元、个人缴费800元、区政府补贴200元，集体补助5000元时计息前新增{formatFen increase}，5001元超限。"

private def showShenzhenRestPay : IO Unit := do
  for hours in [159, 160] do
    let result := CnLaw.Semantics.ShenzhenRestPay.assess ⟨true, true, 672, 160, hours, 648, 672⟩
    IO.println s!"《深圳市员工工资支付条例》第26条：已工作 {hours}/160 小时，随后休息一天 → {repr result}"

private def showShenzhenWageRecipient : IO Unit := do
  let wage := CnLaw.Semantics.ShenzhenWageRecipient.spouseCase
  let checkRecipient := CnLaw.Semantics.ShenzhenWageRecipient.meetsRequirement wage
  IO.println s!"深圳工资支付第16条：配偶现金代领授权 {checkRecipient (.cash 2 false)}，配偶账户 {checkRecipient (.bank 2)}，本人账户 {checkRecipient (.bank 1)}"

private def showTradeUnionFunds : IO Unit := do
  if let some a := CnLaw.Semantics.TradeUnionFunds.assess (CnLaw.Semantics.TradeUnionFunds.sample 0) then
    IO.println s!"    - 工会法第43条：会员工资30万元、非会员20万元，应拨 {formatExactFen a.dueHundredths 100}，实拨6000元，少拨 {formatExactFen a.shortfallHundredths 100}。"

open CnLaw.Semantics.DependentChild in
private def dependentChildDemo : IO Unit := do
  IO.println "工亡职工子女已领取抚恤金，无其他停享事由。第4条是否触发停享？"
  IO.println s!"    - 未完全丧失劳动能力，17周岁 {stopsArt4 true 17 false {}}，18周岁 {stopsArt4 true 18 false {}}"
  IO.println s!"    - 完全丧失劳动能力，18周岁 {stopsArt4 true 18 true {}}"

open CnLaw.Semantics.LaborArbitrationPanel in
private def showArbitrationPanel : IO Unit := do
  IO.println "《劳动争议调解仲裁法》第31、45、46条：三人庭裁决（首席列首）"
  for third in [2_000_000, 3_000_000] do
    let p : Panel := ⟨1_000_000, 2_000_000, third⟩
    let basis := if p.award.1 == .majority then "多数意见" else "无多数，按首席意见"
    IO.println s!"    - {formatFen p.chair}、{formatFen p.first}、{formatFen p.second}：{basis}裁决 {formatFen p.award.2}"
    if let .mustRecord amount := p.minutes .chair then
      let choice := if p.signatureAllowed .chair false then "可不签名" else "应签名"
      IO.println s!"      首席的 {formatFen amount} 意见应记入笔录，首席在裁决书上{choice}"

private def showShanghaiCareFunding : IO Unit := do
  let some ⟨units, some resident⟩ := CnLaw.Semantics.ShanghaiLongTermCare.illustration
    | throw (IO.userError "上海长护险筹资算例缺少分账金额")
  IO.println s!"    - 上海长护险（2026 年第一季度，假设居民人均标准获批为 80 元）：职工医保统筹基金调剂 {formatExactFen units 200}，居民医保统筹基金调剂 {formatFen resident}。"

private def showFirstStartupSubsidy : IO Unit := do
  let startup := CnLaw.Semantics.FirstStartupSubsidy.assess
    CnLaw.Semantics.FirstStartupSubsidy.returningFounder
  unless startup (some ⟨12, 11⟩) == some false && startup (some ⟨12, 12⟩) == some true do
    throw (IO.userError "首次创业补贴运营满一年边界核验失败")
  IO.println "返乡农民工首次开办个体工商户，无排除情形，登记满一年：正常运营11个月未达标，满12个月可考虑补贴。"

private def showShanghaiCarePayment : IO Unit := do
  IO.println "上海长护险（沪府办规〔2025〕19号第14至19、26条，2026年原定标准）"
  let careClaim := CnLaw.Semantics.ShanghaiCarePayment.standard
  let careShare := fun c => match CnLaw.Semantics.ShanghaiCarePayment.fund c with
    | some n => formatExactFen n 100
    | none => "超出模型范围"
  let home := careClaim .home 4 100000
  IO.println s!"    - 分别假设基数1000元，四级居家上门、社区日间、养老机构的基金份额依次为 {careShare home}、{careShare (careClaim .day 4 100000)}、{careShare (careClaim .residential 4 100000)}。"
  IO.println s!"    - 五级社区日间 {careShare (careClaim .day 5 100000)}，四级居家应由工伤保险基金支付时长护险 {careShare { home with workInjuryFund := true }}。"

private def showShanghaiCareEligibility : IO Unit := do
  let care := CnLaw.Semantics.ShanghaiLongTermCare.evaluate 2026
  let some ⟨true, false, false⟩ := care ⟨.employee, 60, true, false, .current 2⟩
    | throw (IO.userError "职工医保人员仍须办理申领基本养老金手续")
  let some ⟨true, true, true⟩ := care ⟨.resident, 60, true, false, .current 2⟩
    | throw (IO.userError "居民医保人员无该手续要求")
  IO.println "上海长护险试点（2026年）：假设均已参保、60周岁、有效二级、未办养老金申领手续，两人均应参保，仅居民医保人员符合一般待遇条件。"

private def showPersonalPensionOpening : IO Unit := do
  let checkOpening := CnLaw.Semantics.PersonalPensionOpening.conforms
    CnLaw.Semantics.PersonalPensionOpening.resident
  let fresh := checkOpening .absent 0 (CnLaw.Semantics.PersonalPensionOpening.residentEvents 7)
  let parallel := checkOpening (.unique 7) 1 [.verifiedViaPlatform 7, .openedFunds, .boundTo 7]
  IO.println s!"个人养老金首次开户（城乡居民基本养老保险）：核对证明、平台开户后开立并绑定资金账户符合路径={fresh}，并开第二户符合路径={parallel}"

private def showGuangdongInjuryExit : IO Unit := do
  let some gd := CnLaw.Semantics.GuangdongInjuryExit.gradeEight false
    | throw (IO.userError "广东八级工伤离职算例应适用两项补助")
  IO.println s!"    - 广东八级工伤离职：基金医疗补助 {gd.fundMedicalFen} 分，单位就业补助 {gd.employerEmploymentFen} 分"

private def showFundReportClock : IO Unit := do
  let remaining := CnLaw.Semantics.FundReportClock.exampleBalance 20
  IO.println s!"社保基金举报合并后已计45个工作日，中止10个工作日，未延期，恢复时余额（工作日）为 {repr remaining}"

private def showCriminalRecidivism : IO Unit := do
  let pair := CnLaw.Semantics.CriminalRecidivism.ordinaryExample
  let checkYears := fun t => CnLaw.Semantics.CriminalRecidivism.recidivist pair
    (CnLaw.Semantics.CriminalRecidivism.fromParole 1 t) 0
  IO.println s!"    - 普通罪、假释考验期2年，期满后4年再犯={repr (checkYears 6)}，期满后6年再犯={repr (checkYears 8)}"

open CnLaw.Semantics.CompanyLaw.CreditorNotice in
private def showCreditorNotice : IO Unit := do
  let label : Timing → String
    | .timely => "期内"
    | .late => "逾期"
    | .unresolved => "待核"
  let published := fun p => label (publication p ⟨31, some 0, none⟩)
  let filing := fun r => match creditor .liquidation r (some 31) ⟨41, some 0, none⟩ with
    | .fileClaim t => label t
    | _ => "不适用申报"
  IO.println s!"    - 无顺延，第31日公告，普通减资{published .reduction}，补亏减资{published .lossCoverage}，清算{published .liquidation}"
  IO.println s!"    - 清算第41日申报，第10日收件则{filing (.received 10)}，确认未收件则{filing .notReceived}，收件未核则{filing .unverified}"

private def showCompanyAssistance : IO Unit := do
  let aid := fun yes amount => Assistance.check 1_000_000_000 90_000_000
    [⟨amount, true, .board true false ⟨7, 7, yes⟩⟩]
  IO.println s!"    - 第163条股本 1000 万元、已资助 90 万元，章程授权董事会 7 人：5 票再资助 10 万元={aid 5 10_000_000}，多 1 元={aid 5 10_000_100}，4 票资助 10 万元={aid 4 10_000_000}"

private def showPaymentOrderClaims : IO Unit := do
  let claims := CnLaw.Semantics.PaymentOrderClaims.exampleClaims
  IO.println s!"支付令（第 16 日）失效项 {claims .lapsed}，可申请执行项 {claims .mayApply}"

private def showSpousalProperty : IO Unit := do
  IO.println ""
  IO.println "《民法典》第1062、1063、1065条：婚内工资8万元、人身损害赔偿3万元、遗嘱指定只归本人5万元"
  let showProperty := fun (label : String) (t : Semantics.SpousalProperty.Agreement) => do
    let s := Semantics.SpousalProperty.totals t Semantics.SpousalProperty.sample
    IO.println s!"    - {label}：共同 {formatFen s.joint}，个人合计 {formatFen (s.first + s.second)}"
  showProperty "无约定" Semantics.SpousalProperty.noAgreement
  showProperty "仅工资约定各自所有" Semantics.SpousalProperty.wagesOnly
  IO.println ""

private def showSupplementaryFiling : IO Unit := do
  let some a := CnLaw.Semantics.SupplementaryFiling.exampleAccount true
    | throw (IO.userError "最后分配前的补报算例应可结算")
  let paid := sumFen (a.rounds.map CnLaw.Semantics.SupplementaryFiling.Round.late)
  IO.println s!"    - 第56条：10万元补报债权首轮不补发，后续实得 {formatFen paid}，补报人承担费用 {formatFen a.filerCostFen}"

private def showCriminalDiscontinuation : IO Unit := do
  IO.println ""
  IO.println "《刑法》第24条：着手后自动有效防止结果发生"
  for harm in [false, true] do
    let result := CnLaw.Semantics.CriminalInchoate.rule .executing .voluntaryEffectivePrevention (some harm)
    IO.println s!"    - 造成损害={harm}，处罚约束={repr result}"
  IO.println ""

private def showBankruptcyCompromise : IO Unit := do
  IO.println ""
  IO.println s!"破产和解（有票者 3 人出席，2 人同意，金额 40 万/60 万元）通过={Compromise.passes Compromise.boundary}，法院不认可时应终止和解并宣告破产={decide (Compromise.outcome Compromise.boundary .refused = .terminateAndDeclareBankruptcy)}"

open CnLaw.Semantics.PensionOverpaymentRecovery in
private def showPensionOverpaymentRecovery : IO Unit := do
  let debt := some (⟨1, 480_000⟩ : Debt)
  let repayment : Recovery := ⟨1, 1, .repayment, 180_000⟩
  let offset (amount : Nat) : Recovery := ⟨1, 2, .offset, amount⟩
  let remaining (history : List (Option Recovery)) :=
    (reconcile debt (some history)).map Ledger.remainingFen
  let afterRepayment := remaining [some repayment]
  let excessive := remaining [some repayment, some (offset 350_000)]
  let settled := remaining [some repayment, some (offset 300_000)]
  IO.println "\n[社会保险经办条例第46条] 基本养老金多领款回收"
  IO.println s!"  退回 1,800 元后的余额：{afterRepayment.map formatFen |>.getD "待核"}"
  IO.println s!"  抵扣 3,500 元：{excessive.map formatFen |>.getD "拦截"}"
  IO.println s!"  抵扣 3,000 元后的余额：{settled.map formatFen |>.getD "待核"}"

open CnLaw.Semantics.PersonalPensionTax in
private def showPersonalPensionTax : IO Unit := do
  let deduction := assessContribution (some .comprehensiveIncome) (some 800000)
  let withdrawal := assessWithdrawal (some 1000000)
  match deduction, withdrawal with
  | some d, some w =>
    let tax := formatExactFen w.separateTaxHundredthsOfFen 100
    IO.println s!"个人养老金：年度可扣除 {formatFen d.deductibleFen}，领取单独计税 {tax}，计入综合所得 {formatFen w.addedToComprehensiveIncomeFen}。"
  | _, _ => IO.println "个人养老金：待核。"

private def printLaborInspectionPeriod : IO Unit := do
  let inspectionOccurrence := date("2022-01-15")
  let inspectionComplaint := date("2025-01-15")
  let inspectionHistory : CnLaw.Semantics.LaborInspectionPeriod.History :=
    ⟨.confirmedAbsent, .confirmedAbsent, .firstOn inspectionComplaint⟩
  let oneOff := CnLaw.Semantics.LaborInspectionPeriod.assess
    (.oneOff inspectionOccurrence) inspectionComplaint inspectionHistory
  let continuing := CnLaw.Semantics.LaborInspectionPeriod.assess
    (.continuing inspectionOccurrence (some (date("2024-12-15"))))
    inspectionComplaint inspectionHistory
  IO.println s!"《劳动保障监察条例》第20条，2025年1月首次投诉：一次性行为 {repr oneOff}，持续至2024年12月 {repr continuing}"

open CnLaw.Semantics.BeijingFlexiblePension in
private def showBeijingFlexiblePension : IO Unit := do
  let check := fun b => assess (july .individualFile) (some b)
  let .invalidBase := check 726900
    | throw (IO.userError "北京个人参保月基数 7269 元应低于下限")
  let .valid fee := check 727000
    | throw (IO.userError "北京个人参保月基数 7270 元应有效")
  IO.println s!"    - 北京 2026 年 7 月个人参保：月基数 7269 元越界，7270 元有效，月缴职工基本养老保险费 {formatExactFen fee 5}。"

private def showBeijingPensionAdjustment : IO Unit := do
  for p in [711800, 711900] do
    let raw := CnLaw.Semantics.BeijingPensionAdjustment2025.beforeTopUp p
    let total := CnLaw.Semantics.BeijingPensionAdjustment2025.adjusted p
    IO.println s!"    - 北京 2025 年养老金调整第二部分第（三）项：原额 {formatFen p}，分档增加后 {formatFen raw}，计入补足后 {formatFen total}"

private def showForeignWorkerRegistration : IO Unit := do
  let job := CnLaw.Semantics.ForeignWorkerRegistration.Employment.overseasContractThenDispatch .representativeOffice
  for day in [30, 31] do
    let result := CnLaw.Semantics.ForeignWorkerRegistration.assess (some job) (some .ordinaryRule) (some day)
    IO.println s!"境外签约派遣至境内代表机构，无协议豁免，就业证件办理后核定第{day}日登记：{repr result}"

private def showShenzhenBonus : IO Unit := do
  let some (.actualTime, bonus) := CnLaw.Semantics.ShenzhenBonus.annualExample
    | throw (IO.userError "深圳未满周期年终奖算例应按实际工作时间折算")
  IO.println s!"    - 深圳市员工工资支付条例第14条第2款：离职时周期未满，无相关约定或规定，年终奖基准12000元，实际工作时间占一半，折算 {bonus} 分。"

private def showSocialInsuranceFundFraud : IO Unit := do
  let some fraud := CnLaw.Semantics.SocialInsuranceFundFraud.assess true 2000000 .otherServiceProvider
    | throw (IO.userError "社会保险经办条例第55条验收例缺少结果")
  IO.println s!"《社会保险经办条例》第55条：其他社会保险服务机构退回{formatFen fraud.returnFen}，罚款{formatFen fraud.minFineFen}至{formatFen fraud.maxFineFen}，协议处理 {repr fraud.service}"

private def showShenzhenSickPay : IO Unit := do
  let some floorFen := CnLaw.Semantics.ShenzhenSickPay.assess
      ⟨true, .illness, true, true⟩ 300000 250000
    | throw (IO.userError "深圳病伤假期工资算例未通过适用条件")
  IO.println s!"《深圳市员工工资支付条例》第23条：假设正常工作时间工资3000元、最低工资2500元，病伤假期工资下限{formatFen floorFen}。"

private def showTrainingSubsidy : IO Unit := do
  let checkTraining := CnLaw.Semantics.TrainingSubsidy.verifiedAndTimely ⟨.absent, .verified⟩
  IO.println s!"职业培训等补贴仅有审核通过的职业技能等级证书，证书与期限均满足（第10 / 11个工作日办结） {checkTraining (.completed 10)} / {checkTraining (.completed 11)}"

private def showMedicalFundConsent : IO Unit := do
  let visit := CnLaw.Semantics.MedicalFundConsent.outpatient 80000
  let hits := CnLaw.Semantics.MedicalFundConsent.itemSix
  IO.println s!"医保范围外800元无同意（第39条第六项） 普通门诊 {hits visit}，抢救 {hits { visit with rescue := true }}"

open CnLaw.Semantics.MedicalProxyPurchase in
private def showMedicalProxyPurchase : IO Unit := do
  IO.println s!"医保代购（条例第17条）：仅参保人证明 {repr (check (.entrusted true) ⟨true, false⟩)}，补交受托女儿证明 {repr (check (.entrusted true) ⟨true, true⟩)}"

private def showShanghaiResidentPensionDeath : IO Unit := do
  let death := CnLaw.Semantics.ShanghaiResidentPensionDeath.juneDeath
  let some true := CnLaw.Semantics.ShanghaiResidentPensionDeath.stopped death true
      ⟨2026, 7, 1, by decide⟩ | throw (IO.userError "七月应停发")
  let some f := CnLaw.Semantics.ShanghaiResidentPensionDeath.funding death true true "户籍所在区"
    | throw (IO.userError "本例应适用原丧葬补助标准")
  IO.println s!"上海城乡居保第十六条：2026年6月15日领取人死亡，7月起停发。家属丧葬补助{formatFen f.familyFen}，市财政承担{formatFen f.municipalFen}，{f.liableDistrict}承担{formatFen f.districtFen}。"

private def showInstitutionProbation : IO Unit := do
  IO.println "《事业单位人事管理条例》第12、13条（聘用合同）"
  for (first, m) in [(true, 35), (true, 36), (false, 36)] do
    let history := if first then "初次就业" else "非初次就业"
    let result := match CnLaw.Semantics.InstitutionProbation.assess first m with
      | none => "期限输入无效"
      | some .belowGeneralTerm => "低于一般期限，第13条未确定试用期"
      | some .termOnly => "达到一般期限，第13条未确定试用期"
      | some (.probation p) => s!"试用期为{p}个月"
    IO.println s!"    - {history}，合同{m}个月：{result}"

private def showShanghaiResidentPensionTransfer : IO Unit := do
  let move := CnLaw.Semantics.ShanghaiResidentPensionTransfer.exampleMove
  let some transfer := CnLaw.Semantics.ShanghaiResidentPensionTransfer.effect move true 3_000_000 12 2
    | throw (IO.userError "跨省市迁户办结算例应接续")
  let some .noTransfer := CnLaw.Semantics.ShanghaiResidentPensionTransfer.rule
      { move with stage := .lawfullyReceiving }
    | throw (IO.userError "已按规定领取待遇的关系不转移")
  IO.println s!"上海城乡居保第十八条：一次性转移{formatFen transfer.lumpSumFen}，原12年续缴2年累计{transfer.cumulativeYears}年；已按规定领取待遇的关系不转移。"

private def showPublicInstitutionRetirement : IO Unit := do
  for remaining in [120, 119] do
    let duty := CnLaw.Semantics.PublicInstitutionRetirement.mustContract 120 remaining true
    IO.println s!"事业单位人事管理条例第14条：本单位连续工作120个月，本人请求聘用至退休，距法定退休年龄{remaining}个月，订约义务 {repr duty}"

open CnLaw.Semantics.WageGuarantee in
private def showWageGuarantee : IO Unit := do
  let rates := fun p => Rates.mk 100 (by decide) 2 p
  let some cut := (relief (.deposited 2) true false false).limit
    | throw (IO.userError "连续两年无欠薪的新增工程应降比")
  let some raised := (increase true false).limit
    | throw (IO.userError "前两年内当地欠薪应提高比例")
  let some listed := (increase true true).limit
    | throw (IO.userError "因拖欠农民工工资列入严重失信主体名单应提高比例")
  unless meets cut (rates 1) && meets raised (rates 3) && meets listed (rates 4) do
    throw (IO.userError "工资保证金临界比例核验失败")
  IO.println "《工程建设领域农民工工资保证金规定》第12、13条（假设基准2%）"
  IO.println "    - 存储后当地连续两年无欠薪的新增工程最高1%，办理前两年内当地欠薪最低3%，因拖欠农民工工资列入严重失信主体名单最低4%。"

private def showPublicInstitutionAbsence : IO Unit := do
  IO.println "《事业单位人事管理条例》第15条（仅核验旷工工作日数）"
  for (r, t) in [(15, 30), (15, 31), (16, 30), (16, 31)] do
    let g := CnLaw.Semantics.PublicInstitutionAbsence.assess r t
    IO.println s!"    - 最长连续{r}日，1年内累计{t}日，连续超限 {g.consecutive}，累计超限 {g.cumulative}"

private def showInstitutionAssessment : IO Unit := do
  let assessment := CnLaw.Semantics.InstitutionAssessment.check .cleared ⟨2, false⟩
  IO.println s!"《事业单位人事管理条例》第16条 连续两年不合格且同意调岗，书面提前29日 / 30日：{repr (assessment (.written 29))} / {repr (assessment (.written 30))}"

private def showLaborInspectionInvestigation : IO Unit := do
  let timelyAt75 := CnLaw.Semantics.LaborInspectionInvestigation.timely 75
  IO.println "《劳动保障监察条例》第17条：复杂案件第75个工作日完成调查，是否限内"
  IO.println s!"    - 未经批准自行延期 / 经负责人批准延长30个工作日：{timelyAt75 ⟨true, false, true⟩} / {timelyAt75 ⟨true, true, true⟩}"

private def showIllegalEmploymentCompensation : IO Unit := do
  let exampleFacts := CnLaw.Semantics.IllegalEmploymentCompensation.gradeEightExample
  IO.println s!"人社部令第9号第5条：无照单位职工八级伤残，年基数100000元，赔偿金（分，治疗期间费用另计）{repr (CnLaw.Semantics.IllegalEmploymentCompensation.awardFen exampleFacts)}"

private def showPensionFutures : IO Unit := do
  let review := fun purpose exchange shortFen =>
    Semantics.PensionFutures.assess ⟨.stockIndex, purpose, exchange, some ⟨shortFen, 100000000⟩⟩
  IO.println "《基本养老保险基金投资管理办法》第38条 股指期货，对冲标的账面价值100万元"
  IO.println s!"    - 日终等额 / 超1元 / 90万元纯投机: {repr (review .established .established 100000000)} / {repr (review .established .established 100000100)} / {repr (review .negated .undetermined 90000000)}"

private def showEnterpriseAnnuityCouncil : IO Unit := do
  let minimumSeats := Semantics.EnterpriseAnnuity.Council.minimumWorkers
  let meetsSeats := Semantics.EnterpriseAnnuity.Council.meetsComposition
  IO.println s!"    - 企业年金第26条第1款：企业代表4人、职工代表3人，外聘理事从2人增至3人。9席至少{minimumSeats 9}名职工代表，达标 {meetsSeats ⟨4, 3, 2⟩}；10席至少{minimumSeats 10}名，达标 {meetsSeats ⟨4, 3, 3⟩}。"

private def showSocialInsuranceArrears : IO Unit := do
  let unpaid : CnLaw.Semantics.SocialInsuranceArrears.Payment := ⟨1000000, 0⟩
  let court := CnLaw.Semantics.SocialInsuranceArrears.courtTest unpaid
  IO.println "社会保险法第63条（期限届满仍欠10000元，余额9999元）"
  IO.println s!"    - 担保余额条件 {repr (CnLaw.Semantics.SocialInsuranceArrears.securityTest unpaid (some 999900))}"
  IO.println s!"    - 申请法院执行条件（未担保／已担保）{repr (court (some false))} / {repr (court (some true))}"

private def showConfiscation : IO Unit := do
  IO.println ""
  let cash := Semantics.CriminalConfiscation.allocate Semantics.CriminalConfiscation.sample
  IO.println "《刑法》第59、60条 没收全部财产（单笔既存债务）"
  IO.println s!"    家属财产 {formatFen cash.excluded}，保留 {formatFen cash.reserved}，先偿 {formatFen cash.paid}，没收 {formatFen cash.confiscated}"
  IO.println ""

private def showCompanyContinuation : IO Unit := do
  IO.println "[8] 专题六：《公司法》（2023修订）资本制度、治理表决与法律责任核验"
  let continuationVote := some (MeetingVotes.mk 100 60 40)
  IO.println s!"    - 第230条营业期限届满、尚未向股东分配财产，股东会决议存续（总100、出席60、赞成40）：股份公司={repr (Continuation.assess .termExpiry false .jsc .resolution continuationVote)}, 有限公司={repr (Continuation.assess .termExpiry false .llc .resolution continuationVote)}"

private def showAdditionalCases : IO Unit := do
  let personal : CnLaw.Semantics.TrustEnforcement.Request :=
    { trustInForce := true, isTrustProperty := true, established := 1,
      amountFen := 100000000, claim := .personal }
  let checkTrust := CnLaw.Semantics.TrustEnforcement.assess
  IO.println s!"《信托法》第17条 {formatFen personal.amountFen} 受托人普通个人债务 / 本财产应担税款"
  IO.println s!"    {repr (checkTrust personal)} / {repr (checkTrust { personal with claim := .tax true })}"
  showConfiscation
  let payment := CnLaw.Semantics.BankruptcyPerformance.paymentExample
  IO.println s!"《企业破产法》第17条第2款：受理后故意误付30万元，致损时 {repr (payment .established)}，未致损时 {repr (payment .negated)}"
  IO.println s!"民法典第 823、824 条（免票旅客伤亡责任，随身电脑毁损）{repr CnLaw.Semantics.PassengerLiability.laptopExample}"
  let licence := CnLaw.Semantics.PatentInvalidation.licenceExample
  IO.println s!"专利法第47条：宣告前已履行许可合同，已付10万元。通常情形 {repr (licence false).refund}，不返还明显违反公平原则时（分）{repr (licence true).refund}"
  CnLaw.Semantics.AssignmentRestriction.demoOutput
  CnLaw.Semantics.PleaSentencingReview.demoOutput
  CnLaw.Semantics.Safekeeping.demoOutput
  let refund := CnLaw.Semantics.TourismRefund.refund ⟨true, false, true⟩ .impossible
    .touristEnds 600000 [⟨.localAgency, 200000, 50000⟩]
  IO.println s!"旅游法第67条：团费600000分，已付地接社200000分可退50000分，解除退款（分）{refund}"
  IO.println "人身保险受益份额（解释三第12条）：首序甲乙丙50:30:20，甲事故前死亡，后一序丁；10万元分配（共同分母、编号与分子，单位分）"
  IO.println (repr (Semantics.BeneficiaryShares.divide 10_000_000 Semantics.BeneficiaryShares.sample))
  let sharedDebt : CnLaw.Semantics.CreditSupport.Document := ⟨"流动性支持", false, true⟩
  let ambiguous := { sharedDebt with suretyPossible := true }
  IO.println s!"《民法典担保制度解释》第36条：同名流动性支持（共同负债／仅两者难辨） {repr (CnLaw.Semantics.CreditSupport.classify sharedDebt)} / {repr (CnLaw.Semantics.CreditSupport.classify ambiguous)}"
  CnLaw.Semantics.ElectronicData.demoOutput
  CnLaw.Semantics.ThroughFreight.demoOutput
  IO.println s!"网络司法拍卖第20、21条（前日中午起算，毫秒）11:58、12:02 同价回放 {repr CnLaw.Semantics.OnlineJudicialAuction.noon}"
  let papers : CnLaw.Semantics.DefenseMeeting.Papers := ⟨true, true, false, true⟩
  for hours in [48, 49] do
    let result := CnLaw.Semantics.DefenseMeeting.assess .custody papers .ordinary .investigating false (hours * 3600)
    IO.println s!"刑诉法第39条 普通案件法援会见，计入 {hours} 小时 → {repr result}"
  CnLaw.Semantics.ForeignLawAscertainment.demoOutput
  let prior := CnLaw.Semantics.TrademarkPriorUse.sample
  let parts := CnLaw.Semantics.TrademarkPriorUse.protectedParts
  IO.println s!"《商标法》（2019 年修正）第59条第3款 原范围 [1]，争议 [1, 2]，甲先用可继续 {parts prior [1, 2]}，甲晚于乙首用 {parts { prior with userFirst := 20190601 } [1, 2]}"
  let allocation := Semantics.AuctionDefault.settle (.resold 130) 30 5 150 10 8
  IO.println s!"网络司法拍卖规定第24条 · 悔拍保证金分配（分） {repr allocation}"

open CnLaw.Semantics.MixedJointGuarantee in
private def showCoreReport : IO Unit := do
  CnLaw.Semantics.MedicalAdvance.demoOutput
  IO.println ""
  IO.println "======================================================================"
  IO.println "  lean-cn-law 中国法律 Lean 4 形式化核验与立法漏洞审计报告"
  IO.println "======================================================================"

  let allSections := allStatutes.flatMap (·.sections)
  let numbered := allSections.filter (·.articleNo > 0)
  let unnumbered := allSections.filter (·.articleNo == 0)
  let totalArts := numbered.length
  let totalOpenTex := countOpenTextureSections numbered
  IO.println s!"[1] 规范骨架覆盖与内核证明（Skeleton Layer）"
  IO.println s!"    - 收录法规/解释数量: {allStatutes.length} 部"
  IO.println s!"    - 条文总数: {totalArts} 条；无条号正文: {unnumbered.length} 个"
  IO.println s!"    - 快照有效、可定位的交叉引用: {resolvedRefs.length} 处（allRefsOk = {allRefsOk resolvedRefs}）"
  IO.println s!"    - 可定位但涉及已废止条款的历史引用: {historicalRefs.length} 处"
  IO.println s!"    - 开放纹理/人类裁量条款数: {totalOpenTex} / {totalArts} 条"
  for st in allStatutes do
    let ot := countOpenTextureSections st.sections
    if st.expectedStartArticle == 0 then
      IO.println s!"      * {st.titleZh}（{st.level.labelZh}）: {st.sections.length} 个无条号正文，含开放纹理节点 {ot} 个"
    else
      IO.println s!"      * {st.titleZh}（{st.level.labelZh}）: {st.sections.length} 条, 编号连续={statuteNumberingOk st}, 开放纹理={ot} 条"

  IO.println ""
  IO.println "[2] 专题一：《劳动合同法》现行计算与修法补丁对比"
  showNoncompete
  let arrears := CnLaw.Semantics.NoncompeteCompensation.periodShortfall (1350000 * 120) (List.replicate 11 259000)
  IO.println s!"    - 离职竞业补偿：11个已付月份的差额 = {arrears / 120 / 100} 元"
  let renewal : Art14RenewalCase :=
    { actualConsecutive := 1, art10Applies := true, events := [⟨.negotiatedExtension 12, true⟩],
      noArt39Or40Exclusion := true, employeeChoice := .proposesRenewal, employerConsentsRenewal := false }
  IO.println s!"    - 第14条与解释（二）第10条：一次固定期限合同，协商累计延长恰满一年，延长期已届满。次数条件满足={twoFixedTermsEstablished renewal.actualConsecutive renewal.art10Applies renewal.events}"
  IO.println s!"      已核实解释（二）适用且生效。劳动者请求续订、单位不同意、无法定排除情形，应订立无固定期限合同：{repr (mustSignOpenEndedAt 20250901 (some ⟨renewal, true⟩))}"
  IO.println s!"      仅作历史对照，双方同意口径在同一事实上的结果：{mustSignOpenEndedWithArt10 .mutualConsentOnly renewal}"

  let wages := CnLaw.Semantics.LaborArbitrationLimitation.wageExample
  let adjustments := CnLaw.Semantics.LaborArbitrationLimitation.adjustmentExample
  IO.println s!"    - 调解仲裁法第27条欠薪算例（在职、终止满一年截止前、次日）：{repr wages}"
  IO.println s!"    - 同条普通争议算例（期内中断、中止92天、届满后才主张）：{repr adjustments}"

  showAnnuityRules
  let plan := CnLaw.Semantics.EnterpriseAnnuity.VestingPlan.exampleEightYears
  let annuity := CnLaw.Semantics.EnterpriseAnnuity.exampleBalances
  let resigned := CnLaw.Semantics.EnterpriseAnnuity.settle plan 72 [] annuity
  let dismissed := CnLaw.Semantics.EnterpriseAnnuity.settle plan 72 [.employerTerminationWithoutWorkerFault] annuity
  let employerShare := fun w : CnLaw.Semantics.EnterpriseAnnuity.WorkerEquity =>
    formatExactFen w.employerNum w.den
  IO.println s!"    - 企业年金第19–22条：示例方案每满一年归属八分之一。满6年普通主动离职，企业缴费及收益归属 {employerShare resigned.worker}；非因职工过错由企业解除，归属 {employerShare dismissed.worker}。"
  let installments := fun loss =>
    CnLaw.Semantics.EnterpriseAnnuityWithdrawal.mayReceive (-24) loss .notSettledAbroad .installments
  IO.println s!"    - 企业年金第24、25条：距规定退休年龄还有24个月，无其他领取事由，能否分次领取？部分丧失劳动能力 {installments .partialLoss}，完全丧失劳动能力 {installments .complete}。"

  for months in [60, 120, 240] do
    let some x := CnLaw.Semantics.AnnualLeaveTransfer.compareForService ⟨12, months, some false⟩ (months + 11) 151 2
      | throw (IO.userError "已核实年休假工龄和151/214日切分应得到结果")
    IO.println s!"    - 年休假累计{months}个月、原单位已安排2天：原单位折算{x.formerWhole}天，离职计薪{x.formerPayDays}天，新单位折算{x.newWhole}天。假设一次承接余数{x.formerRemainder}/365，新单位为{x.newWithCarry}天。"
  let t20 : Tenure := { fullYears := 20, extraMonths := 0 }
  let avg := 1_000_000 -- 社平 10,000 元
  let wBefore := 3_000_000 -- 30,000 元
  let wAfter := 3_000_100  -- 30,001 元
  IO.println s!"    - 第47条第2款“双封顶”非单调悬崖（20年工龄，社平 {formatFen avg}）:"
  IO.println s!"      * 现行法 | 月薪 30,000 元 -> N = {formatFen (severanceFen t20 wBefore avg)}, 2N = {formatFen (unlawfulTerminationDamagesFen t20 wBefore avg)}"
  IO.println s!"      * 现行法 | 月薪 30,001 元 -> N = {formatFen (severanceFen t20 wAfter avg)}, 2N = {formatFen (unlawfulTerminationDamagesFen t20 wAfter avg)}"
  IO.println s!"      * 修法补丁 | 月薪 30,000 元 -> N = {formatFen (severancePatchedFen t20 wBefore avg)}"
  IO.println s!"      * 修法补丁 | 月薪 30,001 元 -> N = {formatFen (severancePatchedFen t20 wAfter avg)} （已证明全局单调，悬崖消除）"
  IO.println s!"    - 第19条试用期阶梯跳变: 35个月合同上限 = {maxProbationMonths (.fixedTerm 35)} 个月 vs 36个月合同上限 = {maxProbationMonths (.fixedTerm 36)} 个月"
  let pwAgreed := 1_500_000
  let pwSamePost := some 1_000_000
  let pwLocalMin := 250_000
  IO.println s!"    - 第20条 vs 实施条例第15条试用期工资底线分裂（约定 15,000 元，同岗最低 10,000 元，当地最低 2,500 元）:"
  IO.println s!"      * 下位法就低口径 = {formatFen (probationWageFloorFen .implArt15Min pwAgreed pwSamePost pwLocalMin)} | 第20条窄域就低口径 = {formatFen (probationWageFloorFen .statuteArt20Min pwAgreed pwSamePost pwLocalMin)} | 现行法就高口径 = {formatFen (probationWageFloorFen .implArt15Max pwAgreed pwSamePost pwLocalMin)} | 修法方案A补丁 = {formatFen (probationWagePatchedFen pwAgreed pwSamePost pwLocalMin)}"

  IO.println ""
  showLaborOvertime

  IO.println ""
  IO.println "[3] 专题二：《个人所得税法》年终奖六大悬崖与补丁对比"
  let cliffs : List (Nat × Nat) :=
    [ (3_600_000, 3_600_100)
    , (14_400_000, 14_400_100)
    , (30_000_000, 30_000_100)
    , (42_000_000, 42_000_100)
    , (66_000_000, 66_000_100)
    , (96_000_000, 96_000_100) ]
  for (b1, b2) in cliffs do
    let n1 := bonusSeparateNetFen b1
    let n2 := bonusSeparateNetFen b2
    let p1 := bonusPatchedNetFen b1
    let p2 := bonusPatchedNetFen b2
    IO.println s!"    - 奖金 {formatFen b1} -> {formatFen b2}:"
    IO.println s!"      * 现行单独计税净得: {formatFen n1} -> {formatFen n2} (倒挂损失: {formatFen (n1 - n2)})"
    IO.println s!"      * 修法补丁(12x扣除)净得: {formatFen p1} -> {formatFen p2} (净增: {formatFen (p2 - p1)})"
  let taxSep := totalTaxSeparateFen 5_000_000 8_400_000 3_000_000
  let taxComb := totalTaxCombinedFen 5_000_000 8_400_000 3_000_000
  IO.println s!"    - 低薪“负税基陷阱”（年薪5万、扣除8.4万、年终奖3万）: 单独计税={formatFen taxSep} vs 合并计税={formatFen taxComb}"
  let subsidy := CnLaw.Semantics.EarlyRetirementTax.assess .earlyRetirement 2025 24_000_000 3
  IO.println s!"    - 提前退休一次性补贴24万元、3年（百分之一分）: {repr subsidy}"

  IO.println ""
  IO.println "[4] 专题三：《民法典》继承编（第1119–1163条）漏洞与守恒验证"
  let notice := CnLaw.Semantics.LegacyAcceptance.Knowledge.beforeDeath (some 75)
  let underCase := CnLaw.Semantics.LegacyAcceptance.assess some .caseDeath 0 notice 76
  let underDraft := CnLaw.Semantics.LegacyAcceptance.assess some .draftNotice 0 notice 76
  IO.println s!"    - 迟75天知死讯时次日接受：案例口径 {repr underCase}，草案口径 {repr underDraft}"
  let pA : DisasterPerson := { id := "甲", hasOtherHeirs := false, generation := 1 }
  let pB : DisasterPerson := { id := "乙", hasOtherHeirs := false, generation := 1 }
  IO.println s!"    - 第1121条第2款“均无其他继承人”字面死锁: coveredByClause2={coveredByClause2 pA pB}, 甲先死={diesBeforeLiteral pA pB}, 乙先死={diesBeforeLiteral pB pA}"
  IO.println s!"    - 第1121条补丁裁决结果: {repr (resolveDeathOrderPatched pA pB)}（严格反对称、全覆盖）"
  let fam : FamilyCase :=
    { spouseId := some "配偶"
      children :=
        [ LinealDescendant.mk "长子" true []
        , LinealDescendant.mk "先亡次子" false
            [ LinealDescendant.mk "孙甲" true []
            , LinealDescendant.mk "孙乙" true [] ] ]
      livingParentIds := []
      widowedInLawIds := []
      hasFetus := false
      siblings := []
      grandparentIds := [] }
  let out := statutoryDistribute fam
  IO.println "    - 代位继承份额守恒示例（配偶 + 长子 + 先亡次子之二孙）:"
  for (who, sh) in out.firstOrderShares do
    IO.println s!"      * {who}: {formatFrac sh}"
  IO.println s!"      * 分配总和: {formatFrac (Frac.sum (out.firstOrderShares.map Prod.snd))}（Lean 4 已证对任意家庭结构恒等于 1/1）"
  let some charges := CnLaw.Semantics.EstateDebts.mixedSettlement true 90_000_000 60_000_000 [30_000_000, 30_000_000]
    | throw (IO.userError "已确认的混合继承算例应适用第1163条")
  let [willShare, legacyShare] := charges.laterNumerators
    | throw (IO.userError "本例应包含遗嘱继承和遗赠两笔所得")
  IO.println "    - 第1163条：法定继承所得60万元，遗嘱继承与遗赠各30万元，应清偿税债90万元。"
  IO.println s!"      * 法定继承先清偿 {formatFen charges.intestatePaid}，遗嘱继承和遗赠分别负担 {formatExactFen willShare charges.denominator}、{formatExactFen legacyShare charges.denominator}。"

  IO.println ""
  IO.println "[5] 专题四：《企业破产法》补充申报、清偿顺位守恒与表决门槛核验"
  showSupplementaryFiling
  let classes : ClaimClasses :=
    { feesFen := 50_000_000, commonBenefitFen := 30_000_000, employeeFen := 120_000_000
      taxSocialFen := 80_000_000, ordinaryFen := 1_000_000_000 }
  let estate := 400_000_000
  let dist := liquidate estate classes
  IO.println s!"    - 第113条清偿顺位（破产财产 {formatFen estate}，债权总额 {formatFen classes.totalFen}）:"
  IO.println s!"      * 破产费用 {formatFen dist.feesFen} / 共益债务 {formatFen dist.commonBenefitFen} / 职工债权 {formatFen dist.employeeFen} / 社保与税款 {formatFen dist.taxSocialFen} / 普通债权 {formatFen dist.ordinaryFen}"
  IO.println s!"      * 分配总额: {formatFen dist.totalFen}（Lean 4 已证恒等于 min(破产财产, 债权总额)，且无清偿倒挂）"
  let cb : ExpenseEvent := { kind := .commonBenefit, amountFen := 60_000_000 }
  let fee : ExpenseEvent := { kind := .fee, amountFen := 80_000_000 }
  let paidGo := payAsYouGo 100_000_000 [cb, fee]
  let paidRank := expensesByPriority 100_000_000 [cb, fee]
  IO.println s!"    - 第43条路径依赖（财产 100 万元，共益债务 60 万元先到期，破产费用 80 万元后到期）:"
  IO.println s!"      * 随时清偿 | 破产费用 {formatFen paidGo.feesFen}, 共益债务 {formatFen paidGo.commonBenefitFen}"
  IO.println s!"      * 静态顺位 | 破产费用 {formatFen paidRank.feesFen}, 共益债务 {formatFen paidRank.commonBenefitFen}"
  let voters : List Voter :=
    [ { claimFen := 500_000_000, secured := true, attends := true, votesYes := true }
    , { claimFen := 500_000_000, secured := true, attends := true, votesYes := true }
    , { claimFen := 500_000_000, secured := true, attends := true, votesYes := true }
    , { claimFen := 600_000_000, secured := false, attends := true, votesYes := false }
    , { claimFen := 400_000_000, secured := false, attends := true, votesYes := false } ]
  IO.println s!"    - 第64条第1款分子口径分裂（3 户担保债权人同意、2 户无担保债权人反对）:"
  IO.println s!"      * 字面口径通过={art64Passes .allYesVoters voters}, 限缩口径通过={art64Passes .unsecuredYesOnly voters}, 同口径补丁通过={art64PatchedPasses voters}"
  let employees : List PlanCreditor := [⟨1, some true, [⟨.employee, 100, 99⟩]⟩]
  let taxes := fun paid => [PlanCreditor.mk 2 (some false) [⟨.tax, 100, paid⟩]]
  let employeeTaxResult := fun group =>
    match art87EmployeeTaxCondition employees group with
    | some true => "满足"
    | some false => "不满足"
    | none => "名册无效"
  IO.println s!"    - 第87条第2款第2项：职工组已通过，税款组未通过，税款债权 100 分。"
  IO.println s!"      * 草案付 100 分：{employeeTaxResult (taxes 100)}；付 99 分：{employeeTaxResult (taxes 99)}"
  let ordinaryGroup := voters.filter (fun v => !v.secured)
  let assentingGroup := ordinaryGroup.map (fun v => { v with votesYes := true })
  let floorFen := dist.ordinaryFen
  let itemResult := fun group planFen =>
    match art87OrdinaryCondition estate classes group planFen with
    | some true => "满足"
    | some false => "不满足"
    | none => "无法比较"
  IO.println s!"    - 第87条第2款第3项（提请批准时普通债权清算可获 {formatFen floorFen}）:"
  IO.println s!"      * 普通债权组未通过，等额{itemResult ordinaryGroup floorFen}，少一分{itemResult ordinaryGroup (floorFen - 1)}"
  IO.println s!"      * 普通债权组已通过，少一分{itemResult assentingGroup (floorFen - 1)}"
  IO.println s!"    - 第113条第3款普通欠薪：{repr (reviewExecutiveWageClaim (.ordinaryArrears 6 400000 600000))}（金额为分，等候法学复核）"
  IO.println s!"    - 已核实适用司法解释第24条的返还工资性收入：{repr (reviewExecutiveWageClaim (.returnedUnderArticle24 .returnedWagesDuringGeneralArrears 4500000 6 600000))}"
  IO.println s!"    - 第31条临界期（行为后第 350 日申请）: 第 360 日受理可撤销={withinAvoidanceWindow 365 0 360}, 第 370 日受理可撤销={withinAvoidanceWindow 365 0 370}"
  IO.println ""
  IO.println "[6] 专题五：劳动与人事争议司法解释适用边界核验"
  let .needsCivilEvidence := CnLaw.Semantics.ThirdPartyWorkInjury.reviewRecognitionGround
      true .priorSuit ⟨none, none⟩
    | throw (IO.userError "应核实是否已向第三人起诉")
  IO.println "    - 以已向第三人起诉为由拒绝认定，案卷未载明起诉情况：须核实起诉事实。"
  let reviewMedical := fun paidFen =>
    CnLaw.Semantics.ThirdPartyWorkInjury.reviewPaymentRefusal true true
      ⟨some true, none⟩ (.medical 1_000_000 (some paidFen))
  for paidFen in [400_000, 0] do
    let .medical excepted balance := reviewMedical paidFen
      | throw (IO.userError "第八条第三款算例应进入医疗费审查")
    IO.println s!"    - 第三人致工伤并已被起诉，同一笔医疗费1万元。已付医疗费例外 {formatFen excepted}，待按待遇条件核验 {formatFen balance}。"
  let filingDelay := CnLaw.Semantics.WorkInjuryFilingPeriod.DelayFinding.confirmed
      (applicant := .worker) CnLaw.Semantics.WorkInjuryFilingPeriod.examplePeriods
  for filed in [381, 382] do
    let some (.assessed excluded counted timely) :=
        CnLaw.Semantics.WorkInjuryFilingPeriod.assessDirect 0 filed 366 .notTimely filingDelay
      | throw (IO.userError "工伤认定申请期算例应进入期限核验")
    let status := if timely then "未超期" else "超期"
    IO.println s!"    - 职工工伤认定申请（基准期限 366 日）：第 {filed} 日申请，扣除 {excluded} 日，计入 {counted} 日，{status}。"
  let wageClaim := WageIOU.route ⟨2_000_000, by decide⟩ true
  IO.println s!"    - 解释（一）第 15 条（工资欠条 2 万元）仅讨薪={repr (wageClaim [])}，兼诉确认劳动关系={repr (wageClaim [.confirmEmployment])}"
  IO.println s!"    - 解释（一）第 32 条（2025-09-01 仅第 1 款废止）: 8 月 31 日第 1 款={repr (interp1Article32ParagraphStatus 1 20250831)}, 9 月 1 日第 1 款={repr (interp1Article32ParagraphStatus 1 20250901)}, 第 2 款={repr (interp1Article32ParagraphStatus 2 20250901)}"
  IO.println s!"    - 解释（二）第 18 条继续履行工资（非双方均有过错 vs 双方均过错）: {repr (continuationWageDecision true true true false [41000, 39000, 42000])} vs {repr (continuationWageDecision true true true true [41000])}"
  IO.println s!"    - 解释（二）第 20 条时效抗辩（一/二审新证据 vs 再审未按前款提出）: {repr (limitationDefense (.firstOrSecondInstance true true))} vs {repr (limitationDefense (.retrial false))}"
  IO.println s!"    - 法释〔2026〕14号事业单位全日制学历教育服务期（费用上限抗辩 vs 违约金酌减）: {repr (publicEducationService true .educationIsTrainingClaimingFeeCap)} vs {repr (publicEducationService true .clearlyDisproportionatePenaltyReduction)}"
  IO.println ""
  IO.println "[7] 民事司法解释：过渡与赔偿示例（限定场景）"
  IO.println s!"    - 2026-06-29 已受理的建工一审，建工（二）过渡条款匹配：{constructionIIArt23 20260629}；道交（二）尚未终审的案件匹配：{trafficIIArt12 none}"
  if let some amount := CnLaw.Semantics.ConstructionTerminationPrice.priceByRatio 8_900_000_000 835 1000 then
    IO.println s!"    - 建工（二）第10条典型案例三：固定总价 × 已采比例 = {amount.numerator}/{amount.denominator} 分（已完工工程价款）"
  IO.println s!"    - 建工价款优先范围 80 元、抵押 60 元，同一财产可分配 100 元（两项权利均已认定）：{repr (constructionMortgagePayments 10000 8000 6000)} 分"
  let machine : FloatingMortgageCase := ⟨1, .purchase, true⟩
  let seller : PriceClaim := ⟨1, .sellerMortgage, true, some ⟨10, some 102⟩⟩
  let financier : PriceClaim := ⟨1, .priceFinancierMortgage, true, some ⟨10, some 101⟩⟩
  let late := { financier with registration := some ⟨11, some 103⟩ }
  IO.println s!"    - 担保制度解释第57条：价款融资抵押权人第10日登记={art57FloatingPriority machine financier}，逾期一日={art57FloatingPriority machine late}"
  IO.println s!"      同一设备上出卖人和价款融资方的抵押均在第10日登记，融资方登记在先：融资方先受偿={art57ClaimOrder machine seller financier == some .claimant2}"
  IO.println s!"    - 道交受偿损失上限 100 元、已收到 60 元，新的 70 元给付请求：尚可计入受偿 {formatFen (remainingCappedPayment 10000 6000 7000)}"
  IO.println s!"    - 人身损害赔偿年限：60 岁 {personalInjuryYears 60} 年，61 岁 {personalInjuryYears 61} 年，75 岁 {personalInjuryYears 75} 年"
  IO.println ""
  showCompanyContinuation
  IO.println s!"    - 第214条第3款多轮转增底线（资本 100 万、公积金 80 万）: 单轮 55 万合法={reserveConversionValid 100 80 55}, 56 万合法={reserveConversionValid 100 80 56}; 多轮[20,20]合法={reserveConversionRoundsValid 100 80 [20, 20]}"
  showCreditorNotice
  IO.println s!"    - 第236/237条非破产清算分流（债务总计 100 万，资产 80 万）: 须转破产清算={art237MustApplyBankruptcy 80_000_000 { feesFen := 10_000_000, employeeFen := 30_000_000, taxFen := 10_000_000, debtFen := 50_000_000 }}"
  IO.println s!"    - 第265条第（二）项50%控股股东字面漏空: 49%={isControllingLiteral 49 100 true}, 50%={isControllingLiteral 50 100 true}, 51%={isControllingLiteral 51 100 true} | 补丁后 50%={isControllingPatched 50 100 true}"
  IO.println s!"    - 第252条未出资罚款区间倒挂（10 万元，精确整数交叉相乘/分取整）: 一般最低 {formatFen art252GeneralMinFen}, 情节严重最高 {formatFen (art252SeriousMaxFloorFen 10_000_000)} | 101分情节严重精确下限 {art252SeriousMinCeilFen 101} 分"
  IO.println s!"    - [排期观察] 第115条 vs 第159条排期窗口（第30日开会）: 第15日通知时第12日过户重叠={inRegisterFreezeLiteral 12 30}, 提前至第10日通知时第9日过户重叠={inRegisterFreezeLiteral 9 30}"
  IO.println s!"    - 第52条+第66条失权补缴（最大余数法）: [1,1,1]分100分={repr (backfillExactFen [1, 1, 1] 100)}, [0,1,1]分1分={repr (backfillExactFen [0, 1, 1] 1)}, [2,1,1]分2分={repr (backfillExactFen [2, 1, 1] 2)}"
  IO.println s!"    - 第15条第3款特定全员回避（含为实际控制人担保且全部股东受其支配）: 现行内部通过={art15GuaranteePasses 0 0 0}, 补丁一致书面同意={art15GuaranteePatched 0 0 0 true}"
  IO.println s!"    - 第152条授权资本股本占比（初始100股，假设动态两轮[50,75]）: 总股本={repr (applyDynamicTranches 100 [50, 75])}, 静态允许={authCapStaticValid 100 [50, 75]}"
  IO.println s!"    - 第116条股份公司无最低出席门槛（限定前提下1亿股中仅1股出席赞成2/3特别决议）: 通过={jscResolutionPasses true 100_000_000 1 1}"
  let generalVote : MeetingVotes := ⟨500, 300, 210⟩
  let classVote : MeetingVotes := ⟨100, 90, 59⟩
  let voteResult := fun (classRecord : Option MeetingVotes) =>
    match art146CapitalReductionVote (some generalVote) classRecord with
    | none => "资料不足或票数矛盾"
    | some true => "两场均达标"
    | some false => "未达标"
  IO.println "    - 第146条第1款，减资议案的股东会赞成表决权为 210/300。"
  IO.println s!"      * 类别股会议 59/90：{voteResult (some classVote)}；60/90：{voteResult (some { classVote with yes := 60 })}；缺少记录：{voteResult none}。"
  IO.println ""
  IO.println "[9] 专题七：《刑法》第69条：同次判决中数项普通有期徒刑的执行区间"
  for terms in [[180, 120, 119], [180, 120, 120]] do
    let some r := CnLaw.Semantics.CriminalLaw.art69FixedTermRange terms
      | throw (IO.userError "第69条审计算例的单项刑期超出模型范围")
    IO.println s!"    - 各罪宣告刑 {terms} 个月，合计 {terms.sum} 个月，可选 {r.lowerMonths} 至 {r.upperMonths} 个月"
  IO.println ""
  IO.println "[10] 《民法典》定金限额与救济择一核验（适用条件由外部法律判断确定）"
  let deposit := effectiveDepositFifthFen 1_000_000 300_000
  IO.println s!"    - 标的1万元、实际交付3000元: 有效定金 {formatFifthFen deposit}, 超额交付款 {formatFifthFen (excessFifthFen 1_000_000 300_000)}"
  IO.println s!"      * 收受方违约时有效定金部分双倍返还 {formatFifthFen (receiverDefaultReturnFifthFen 1_000_000 300_000)}，其中本金 {formatFifthFen deposit}；超额款另行处理"
  IO.println s!"    - 可赔损失2500元、可支持违约金3000元，分别选择的净救济（不含本金返还）:"
  IO.println s!"      * 定金条款 {formatFifthFen (chosenNetReliefFifthFen .deposit deposit 250_000 300_000)} / 违约金条款 {formatFifthFen (chosenNetReliefFifthFen .liquidatedDamages deposit 250_000 300_000)}，二者不得叠加"
  IO.println s!"    - 标的100.01元、交付20.01元: 精确有效定金 {formatFifthFen (effectiveDepositFifthFen 10_001 2_001)}（不规定不足一分的结算方法）"
  IO.println ""
  IO.println s!"债权人代位权：裁判确认两层债权为 8 万、5 万元，累计收款 3 万元后余额（分）为 {repr (CnLaw.Semantics.CreditorSubrogation.settle .ordinary (some 5_000_000) .ordinary 8_000_000 5_000_000 3_000_000)}。"
  IO.println "《民法典》第716–718条：经同意转租，出租人与承租人未另行约定"
  let some term := CnLaw.Semantics.LeaseTerms.subletTerm (some true) (some false) 8 12
    | throw (IO.userError "已知同意和确定租期的转租应当适用第717条")
  IO.println s!"    - 原租期剩8个月，转租12个月。其中 {term.withinRemaining} 个月在剩余租期内，超出的 {term.excessAgainstLessor} 个月对出租人无约束力。"
  IO.println ""
  IO.println "[11] 《民法典》普通还款抵充核验（适用条件与合法余额已确认）"
  let debt : CnLaw.Semantics.ContractPayment.DebtAmounts := ⟨10_000, 20_000, 1_000_000⟩
  let some paid := CnLaw.Semantics.ContractPayment.statutoryAllocation true 100_000 debt
    | throw (IO.userError "第561条不足额给付算例应当适用")
  let left := CnLaw.Semantics.ContractPayment.remaining 100_000 debt
  IO.println "    - 第561条：费用100元、利息200元、本金1万元，还款1000元:"
  IO.println s!"      * 抵充费用 {formatFen paid.feesFen} / 利息 {formatFen paid.interestFen} / 本金 {formatFen paid.principalFen}"
  IO.println s!"      * 剩余本金 {formatFen left.principalFen}（静态余额下分次与合并付款的结果相同）"
  IO.println s!"    - 多付一分时，本笔未抵充余额 {formatFen (CnLaw.Semantics.ContractPayment.unappliedFen 1_030_001 debt)}；返还或其他抵充依据另行确定"
  let proportional := CnLaw.Semantics.ContractDebtAllocation.allocate .proportional 300_000 600_000 400_000
  IO.println s!"    - 第560条：两笔同顺位债务6000元、4000元，付3000元: {formatExactFen proportional.firstNum proportional.denominator} / {formatExactFen proportional.secondNum proportional.denominator}"
  let fractional := CnLaw.Semantics.ContractDebtAllocation.allocate .proportional 1 1 2
  IO.println s!"      * 余额1分、2分，付1分: {formatExactFen fractional.firstNum fractional.denominator} / {formatExactFen fractional.secondNum fractional.denominator}（不擅自舍入或分派尾差）"
  let designated := CnLaw.Semantics.ContractDebtAllocation.allocationFor true .designatedSecond false ⟨0, 0, 0⟩ ⟨1, 0, 0⟩ 100 100 100
  let unknown := CnLaw.Semantics.ContractDebtAllocation.allocationFor true .unspecified false ⟨0, 0, 0⟩ ⟨1, 0, 0⟩ 100 100 100
  let excess := CnLaw.Semantics.ContractDebtAllocation.allocationFor true .designatedSecond false ⟨0, 0, 0⟩ ⟨1, 0, 0⟩ 101 100 100
  IO.println s!"    - 合法指定第二债优先: {repr designated}；顺位未确认: {repr unknown}；指定超额: {repr excess}（none 表示待判断）"
  IO.println ""
  IO.println "《民法典》第570至574条 法定提存"
  let deposited := CnLaw.Semantics.StatutoryDeposit.effects true true .missingCreditor (.original 40) 100 (some .creditor)
  if let some delivery := deposited then
    IO.println s!"    - 第571条：欠100件，合法提存后视为交付 {delivery.delivered} 件，剩余 {delivery.outstanding} 件"
  IO.println ""
  IO.println "[12] 《民法典》第278条业主共同决定的数量门槛"
  let records := CnLaw.Semantics.OwnersBallots.renewalParcels
  for (label, rule) in [("东莞未回票不计参与", CnLaw.Semantics.OwnersBallots.LocalRule.dongguan),
      ("上海已选随多数", .shanghai (some .followMajority)), ("上海已选视为弃权", .shanghai (some .abstain))] do
    let some b := CnLaw.Semantics.OwnersBallots.tally true rule records
      | throw (IO.userError "百户验收名册应可计票")
    let some passed := numericalResult .propertyServiceProvider b
      | throw (IO.userError "归集后的数字应满足输入约束")
    IO.println s!"    - 续聘物业，{label}：{b.owners.participating}人参与、{b.owners.approving}人同意，等面积算例的数量门槛通过={passed}"
  let ownersVote := uniformBallot 120 80 45
  IO.println "    - 已依法计数的120名等面积业主，80名有效参与、45名同意:"
  IO.println s!"      * 使用维修资金: {repr (numericalResult .useMaintenanceFunds ownersVote)}；筹集维修资金: {repr (numericalResult .raiseMaintenanceFunds ownersVote)}"
  IO.println s!"    - 80名参与、60名同意时，筹集维修资金: {repr (numericalResult .raiseMaintenanceFunds (uniformBallot 120 80 60))}"
  IO.println "    - some true/false 仅表示数量门槛满足/不满足，none 表示数字输入无效；不认定决议整体效力。"
  let sharedRisk : CnLaw.Semantics.DoubleInsurance.Risk := ⟨1, 1, some ⟨1, .ownership⟩, 1⟩
  let insured : CnLaw.Semantics.DoubleInsurance.Portfolio :=
    ⟨[⟨1, sharedRisk, 80_000_000⟩, ⟨2, sharedRisk, 40_000_000⟩], 100_000_000, some 2⟩
  IO.println "《保险法》第56条第2、4款：普通财产保险，已核实两份独立有效保单及完整保险人名册，保险价值100万元，保额80万元和40万元，应赔60万元"
  match CnLaw.Semantics.DoubleInsurance.settle .ordinaryProperty .complete
      (some insured) (some 60_000_000) .statutoryDefault with
  | .statutory shares =>
    for (insurer, num) in shares.numerators do
      IO.println s!"    - 保险人 {insurer} 承担 {formatExactFen num shares.denominator}"
  | outcome => IO.println s!"    - {repr outcome}"
  IO.println ""
  IO.println "[13] 专题九：民间借贷司法解释（第24–29条）借期与逾期利息、本金及利率上限"
  let plLpr := 345
  let plCap := lprCapBps plLpr
  let plPrincipal := 10_000_000
  let plComp := compoundAmountNum plPrincipal plCap 2
  let plSimp := simpleCapAmountNum plPrincipal plCap 2
  let .contemporaneousLpr fromDay rate := overdueInterest true (.agreed 0) .absent 21 30 300 plLpr
    | throw (IO.userError "应核对仅免借期利息时的逾期起算日与利率")
  IO.println s!"    - 仅免借期利息，未约定逾期利率，出借人已主张逾期违约责任。第30日核算，自第{fromDay}日起按 {rate} bps。"
  IO.println s!"    - 第25条 4倍LPR上限（1年期LPR=3.45%）: {plCap} bps (13.80%)"
  IO.println s!"    - 第26条砍头息本金还原（借据10万元预扣1万元）: 实付本金 = {repr (art26ActualPrincipalFen 10_000_000 1_000_000)} 分"
  IO.println s!"    - 第27条复利双约束（本金10万元、满额13.80%复利2期）: 第1款复利分子 = {plComp}, 第2款单利封顶分子 = {plSimp}, 最终支持 = {art27SupportedAmountNum plPrincipal plCap plLpr 2}（差额 1,904.40 元依法不予支持）"
  IO.println s!"    - 第29条逾期利率+违约金+其他费用总封顶（10%+5%+3% = 18%）: 受保护总费率 = {art29ProtectedTotalBps (some 1000) (some 500) (some 300) plLpr} bps | 仅逾期8%（其余none）= {art29ProtectedTotalBps (some 800) none none plLpr} bps"
  IO.println ""
  IO.println "[14] 《刑法》第70、71条：漏罪先并后减 vs 新罪先减后并（以原判既定执行刑为输入的整月模型）"
  let some o70Cap := CnLaw.Semantics.CriminalSentenceMerge.art70OmittedCrimeMerge 180 (some 120) 180
    | throw (IO.userError "第70条典型算例应当适用")
  let some o71Cap := CnLaw.Semantics.CriminalSentenceMerge.art71NewCrimeMerge 180 (some 120) 180
    | throw (IO.userError "第71条典型算例应当适用")
  IO.println s!"    - 原判15年已服10年另判15年 | 漏罪(第70条)总刑期 [{o70Cap.totalActualRange.lowerMonths}, {o70Cap.totalActualRange.upperMonths}] 月 vs 新罪(第71条)总刑期 [{o71Cap.totalActualRange.lowerMonths}, {o71Cap.totalActualRange.upperMonths}] 月"
  let some o70Inv := CnLaw.Semantics.CriminalSentenceMerge.art70OmittedCrimeMerge 240 (some 12) 180
    | throw (IO.userError "第70条35年跨档算例应当适用")
  let some o71Inv := CnLaw.Semantics.CriminalSentenceMerge.art71NewCrimeMerge 240 (some 12) 180
    | throw (IO.userError "第71条35年跨档算例应当适用")
  IO.println s!"    - 原判20年已服1年另判15年(35年跨档边界) | 漏罪(第70条)总刑期 [{o70Inv.totalActualRange.lowerMonths}, {o70Inv.totalActualRange.upperMonths}] 月 vs 新罪(第71条)总刑期 [{o71Inv.totalActualRange.lowerMonths}, {o71Inv.totalActualRange.upperMonths}] 月（按本口径，新罪累计总服刑上限低48个月）"
  IO.println ""
  IO.println s!"网购退货：第 100 日签收，未顺延时，第 107 日恰在截止时刻通知为 {repr (CnLaw.Semantics.OnlineReturns.noticeTiming 100 107 107 (some false))}，当日时刻待查为 {repr (CnLaw.Semantics.OnlineReturns.noticeTiming 100 107 107)}，第 108 日通知为 {repr (CnLaw.Semantics.OnlineReturns.noticeTiming 100 108 107)}。"
  IO.println s!"预付式消费：订约前已在别店获得相同服务，约定无条件十日退款，第八日请求返还本金，依据为 {repr CnLaw.Semantics.PrepaidRefundEligibility.demo}。"
  IO.println "[15] 《民法典》第414条第1款：两笔抵押权清偿顺位与精确分配"
  let some earlierRegistered := distribute true 500_000 ⟨600_000, .registered 20⟩ ⟨400_000, .registered 10⟩
    | throw (IO.userError "第414条不同登记时间算例应当确定顺位")
  IO.println "    - 第一笔6000元在第20序号登记、第二笔4000元在第10序号登记，变价5000元:"
  IO.println s!"      * 第一笔 {formatExactFen earlierRegistered.firstNum earlierRegistered.denominator} / 第二笔 {formatExactFen earlierRegistered.secondNum earlierRegistered.denominator}（第二笔登记在先，先足额受偿）"
  let some bothUnregistered := distribute true 300_000 ⟨600_000, .unregistered⟩ ⟨400_000, .unregistered⟩
    | throw (IO.userError "第414条未登记抵押算例应当按比例分配")
  IO.println s!"    - 两笔均未登记，债权6000元、4000元，变价3000元: {formatExactFen bothUnregistered.firstNum bothUnregistered.denominator} / {formatExactFen bothUnregistered.secondNum bothUnregistered.denominator}"
  let fractionalMortgage := distribute true 1 ⟨1, .unregistered⟩ ⟨2, .unregistered⟩
  let tiedRegistration := distribute true 100 ⟨1, .registered 10⟩ ⟨2, .registered 10⟩
  IO.println s!"    - 未登记债权1分、2分，变价1分: {repr fractionalMortgage}；同刻登记: {repr tiedRegistration}（none 表示交回查明，不作任意排序）"
  IO.println "《民法典》第415/416/456条担保物权跨类竞合与超级优先权顺位"
  let spFloat := CnLaw.Semantics.SecurityPriority.SecurityRight.mortgage (some 50)
  let spDay10 := CnLaw.Semantics.SecurityPriority.SecurityRight.pmsi 100 (some 110)
  let spDay11 := CnLaw.Semantics.SecurityPriority.SecurityRight.pmsi 100 (some 111)
  let ord10 := CnLaw.Semantics.SecurityPriority.pairwisePriority spDay10 spFloat
  let ord11 := CnLaw.Semantics.SecurityPriority.pairwisePriority spDay11 spFloat
  IO.println s!"    - 同一动产、权利人资格及期限已核定且届满日不顺延；第50日浮动抵押(80万) vs 第100日交付价款抵押(60万)，变价100万元:"
  IO.println s!"      * 第110日(恰满10日)登记: {repr ord10}, 分配={repr (CnLaw.Semantics.SecurityPriority.distributeStrictPriority 100_000_000 60_000_000 80_000_000 ord10)}"
  IO.println s!"      * 第111日(晚1日)登记:   {repr ord11}, 分配={repr (CnLaw.Semantics.SecurityPriority.distributeStrictPriority 100_000_000 60_000_000 80_000_000 ord11)}"
  IO.println s!"    - 留置权 vs 第110日超级优先权: {repr (CnLaw.Semantics.SecurityPriority.pairwisePriority .lien spDay10)}"
  IO.println ""
  IO.println "《刑法》第65、66、78、81、99条减刑、累犯与假释边界"
  showCriminalRecidivism
  IO.println s!"    - 原判15个月，二分之一为7.5个月；达到底线的第一个整月采样值={CnLaw.Semantics.CriminalCommutationParole.ceilHalfMonths 15}个月, 连减[4,5,6]后锁定={CnLaw.Semantics.CriminalCommutationParole.applyCommutationRounds 15 [4, 5, 6]}个月"
  IO.println s!"    - 暴力重罪假释10年红线: 119个月(已服60月)={repr (CnLaw.Semantics.CriminalCommutationParole.paroleStatutoryEligible ⟨.fixedTerm 119, some 60, false, true, false⟩)} vs 120个月(已服119月+最高法核准)={repr (CnLaw.Semantics.CriminalCommutationParole.paroleStatutoryEligible ⟨.fixedTerm 120, some 119, false, true, true⟩)}"
  IO.println ""
  IO.println "《民法典》第585–588条：同一合同下，裁决金额怎样影响救济选择"
  let ld : CnLaw.Semantics.LiquidatedDamagesAdjustment.LdAdjustmentInput :=
    ⟨some 25_000_000, 10_000_000, .decrease, true, false, some 13_000_000⟩
  let compareRemedy := fun choice input =>
    ((CnLaw.Semantics.LiquidatedDamagesAdjustment.chosenRemedyNetReliefFifthFen
      choice 100_000_000 20_000_000 ⟨true, true⟩ input).map formatFifthFen).getD "待裁决"
  IO.println "    - 标的100万元，实交定金20万元，罚则适用，实际损失10万元，约定违约金25万元。"
  IO.println s!"    - 如裁决支持13万元违约金，选择违约金得 {compareRemedy .liquidatedDamages ld}，选择定金得 {compareRemedy .depositClause ld}。"
  IO.println s!"    - 如裁决维持原约定，选择违约金得 {compareRemedy .liquidatedDamages {ld with awardFen := some 25_000_000}}。"
  IO.println "混合共同担保与保证期间（民法典第392、692–694条；担保制度解释第13、14、18条）"
  let split := art392Enforce 100_000_000 (some 60_000_000) 100_000_000
  IO.println s!"    - 100万元债务、60万元债务人物保：第三人承担 {formatFen split.fromThirdPartyFen}"
  let equalShare : Share := ⟨1, 2, by decide, by decide⟩
  let describe := fun (claim : ContributionDecision) => match claim with
    | .awarded amt => formatExactFen amt.numerator amt.denominator
    | .rejected => "不予支持"
    | .undetermined => "待核定"
  let byAgreement := art13Contribution split.fromThirdPartyFen (.agreedPaymentShare equalShare) (some 10_000_000)
  let byLaw := art14AssignedClaim .shareAsGuarantor split.fromThirdPartyFen (.proportionalLoss equalShare) (some 10_000_000)
  let assigned := art14AssignedClaim .enforceAsCreditor split.fromThirdPartyFen (.proportionalLoss equalShare) (some 10_000_000)
  IO.println s!"    - 代偿40万元、已查明不能追偿10万元：约定按实付额平分 {describe byAgreement}，法定按比例平分 {describe byLaw}，受让人以债权人身份请求担责 {describe assigned}"
  let deadline := effectiveGuaranteeEndDay 152 (some 180) none
  let firstActions : EnforcementHistory := ⟨.first 180, .first 181⟩
  IO.println s!"    - 约定第180日届满，当日起诉债务人、次日首次向保证人请求：一般保证 {repr (art693Timely .general 152 deadline firstActions)}，连带责任保证 {repr (art693Timely .jointAndSeveral 152 deadline firstActions)}"
  let timelyActions : EnforcementHistory := ⟨.first 179, .first 180⟩
  IO.println s!"    - 两种保证都及时行权，第260日一般保证拒绝权消灭：时效起算日分别为 {repr (art694StartDay .general 152 deadline timelyActions (some 260))} 与 {repr (art694StartDay .jointAndSeveral 152 deadline timelyActions (some 260))}"
  IO.println s!"    - 解释第18条：第三人承担40万元赔偿责任并追回10万元，债务人对同一债务所设物保仍有效：{repr (art18DebtorRecourse (.compensation 40_000_000) 10_000_000 true)}"
  IO.println ""
  IO.println "《企业职工带薪年休假实施办法》第5、12条：同年度换单位的年休假折算"
  let oldArranged := 2
  let newLeave := proratedDays 214 .five
  let oldPay := terminationPayDays 151 .five oldArranged
  IO.println s!"    - 平年连续就业，5天档，原单位151个日历日已安排{oldArranged}天，离职未休假计薪{oldPay}天；新单位214个日历日可休{newLeave}天。新单位按折算数安排时，两单位共安排{oldArranged + newLeave}天。"

  IO.println "《税收征收管理法》第52条第2款：已过三年、仍在五年以内的累计少缴金额边界"
  let dates : CnLaw.Semantics.TaxRecovery.Dates := ⟨1, 100, 200, 101⟩
  let classify := fun amount => CnLaw.Semantics.TaxRecovery.classify amount dates
  IO.println s!"    - 99,999.99 元: {repr (classify 9_999_999)}；100,000.00 元: {repr (classify 10_000_000)}（仅满足延长条件）"

  IO.println "消费欺诈增加赔偿（第55条第1款、条例第49条；仅限已查明的有偿交易）"
  let consumerFacts := CnLaw.Semantics.ConsumerFraud.ordinaryClaim
  let consumerResult := fun p => CnLaw.Semantics.ConsumerFraud.evaluate (some consumerFacts) p
  IO.println s!"    - 价款166.66元：{repr (consumerResult (some 16666))}；166.67元：{repr (consumerResult (some 16667))}（金额单位：分，仅增加赔偿）"
  IO.println s!"    - 1分钱交易：{repr (consumerResult (some 1))}；零基数：{repr (consumerResult (some 0))}；基数待核：{repr (consumerResult none)}"
  IO.println s!"    - 仅以无误导且不影响质量的材料瑕疵为据：{repr (CnLaw.Semantics.ConsumerFraud.evaluate (some { consumerFacts with soleMaterialDefectBasis := true }) (some 16667))}；退款与其他法律救济另核。"

  IO.println "国办发〔2009〕66号第6条：跨省就业后的基本养老金领取地"
  let pensionLocation := CnLaw.Semantics.PensionBenefitLocation.resolve
  let some (.formerTenYears ⟨2, 120⟩) := pensionLocation (abcClaim 119)
    | throw (IO.userError "C累计119个月时应选B")
  let some (.currentTenYears 3) := pensionLocation (abcClaim 120)
    | throw (IO.userError "C累计120个月时应选C")
  IO.println "    - 已满足领取条件，A累计180个月、B累计120个月，当前关系在C。C累计119个月选B，满120个月选C。"
  let some (.temporaryOnlyConsolidation 0) := resolveBenefit temporaryOnlyExample
    | throw (IO.userError "经核实只有临时账户时应归集到户籍地H")
  let some (.formerTenYears ⟨2, 120⟩) := resolveBenefit movedHouseholdExample
    | throw (IO.userError "资格时户籍在H, 办理前迁到C时仍应选B")
  IO.println "    - 只有B、C两地临时账户：归集到户籍地H。"
  IO.println "    - 资格时户籍在H，办理前迁到C；当前一般关系在C且119个月，原B满120个月，仍选B。"

  IO.println "重新就业后再次失业的失业保险金期限（单位：月）"
  let assessDuration := CnLaw.Semantics.UnemploymentBenefitDuration.assess
  let describeDuration : CnLaw.Semantics.UnemploymentBenefitDuration.Outcome → String
    | .resumePrior months => s!"新增 0，可续领 {months}"
    | .combined added total => s!"核定新增 {added}，合并可领 {total}"
    | .needsReview => "待核"
    | .noCurrentPayment => "当前不支付"
  let short := CnLaw.Semantics.UnemploymentBenefitDuration.shortExample
  IO.println s!"    - 原核定 12、已领 5，再就业和重新缴费均为 11，再次非自愿失业且已登记求职：{describeDuration (assessDuration short)}"
  for old in [6, 7] do
    let c := CnLaw.Semantics.UnemploymentBenefitDuration.capExample old
    IO.println s!"    - 本轮缴费满 60，旧余额 {old}：{describeDuration (assessDuration c)}"

  IO.println "《机关事业单位职业年金办法》第4、6、7条：个人缴费基数 10,000 元的初始入账"
  let base := CnLaw.Semantics.OccupationalAnnuity.exampleBaseFen
  let post := CnLaw.Semantics.OccupationalAnnuity.post
  let full := post .fullyFiscal base
  let other := post .notFullyFiscal base
  let fmt := fun amount => formatExactFen amount CnLaw.Semantics.OccupationalAnnuity.fenDenominator
  IO.println s!"    - 财政全额供款：个人实账{fmt full.personalCash}，单位实账{fmt full.unitCash}、先记账{fmt full.unitBooked}。"
  IO.println s!"    - 非财政全额供款：个人实账{fmt other.personalCash}，单位实账{fmt other.unitCash}、先记账{fmt other.unitBooked}。"

  IO.println "《城乡养老保险制度衔接暂行办法》第5–7条：个人账户、缴费月归属和重复缴费清退"
  let l := CnLaw.Semantics.PensionSystemTransition.sixMonthLedger
  let some toResident := CnLaw.Semantics.PensionSystemTransition.settle .toResident l
    | throw (IO.userError "职保转居保算例的台账应可对账")
  let some toEmployee := CnLaw.Semantics.PensionSystemTransition.settle .toEmployee l
    | throw (IO.userError "居保转职保算例的台账应可对账")
  IO.println s!"    - 居保{l.residentMonths.length}个月，职保{l.employee.length}个月，重叠{l.residentMonths.length - l.residentOnly.length}个月。"
  IO.println s!"    - 职保转居保：职保账户全额划转{formatFen toResident.transferredFen}；合计{toResident.credited.length}个月，其中居保来源{l.residentOnly.length}个月。"
  IO.println s!"    - 居保转职保：居保账户全额划转{formatFen toEmployee.transferredFen}；仅计职保{toEmployee.credited.length}个月。"
  IO.println s!"    - 两向均退还居民个人缴费{formatExactFen toResident.personalRefundTwelfths 12}、集体补助{formatExactFen toResident.collectiveRefundTwelfths 12}；清退后转入方账户为{formatExactFen toResident.destinationAfterTwelfths 12}。"
  showShanghaiResidentPension

  showUnemploymentMedicalInsurance

  let .resumeFrom year month := CnLaw.Semantics.ShanghaiPensionResumption.aprilCase
    | throw (IO.userError "上海城乡居保刑满申请算例缺少起发月")
  IO.println s!"上海城乡居保（沪人社规〔2024〕4号五（五））3 月刑满，4 月申请并经审核，{year} 年 {month} 月起恢复发放。"

  IO.println "离境定居后职工基本养老保险个人账户（社会保险法第14条、人社部令第13号第6条第1款）"
  let describeAccount : CnLaw.Semantics.PensionAccountAbroad.Outcome → String
    | .retain => "保留账户，不终止、不支付"
    | .terminateAndPay fen => s!"终止关系并向本人一次性支付 {formatFen fen}"
    | .needsReview => "待核"
    | .outOfScope => "不适用本模型"
  let assessAccount := CnLaw.Semantics.PensionAccountAbroad.assess
  let applied := CnLaw.Semantics.PensionAccountAbroad.applicationOnlyExample
  let confirmed := CnLaw.Semantics.PensionAccountAbroad.completedExample
  IO.println s!"    - 账户储存额80,000元，只提交书面申请：{describeAccount (assessAccount applied)}。"
  IO.println s!"    - 经书面告知并由本人书面确认：{describeAccount (assessAccount confirmed)}。"

  showEmployeePensionPaymentMonths
  showLaborDispatch
  IO.println "《民法典》第301/305-306条按份共有处分门槛与优先购买权分层期限"
  IO.println s!"    - 100份中66份 vs 67份处分: {CnLaw.Semantics.CoOwnershipPreemption.isDisposalApproved ⟨.byShares, false, false, 66, 100, 0, 0⟩} vs {CnLaw.Semantics.CoOwnershipPreemption.isDisposalApproved ⟨.byShares, false, false, 67, 100, 0, 0⟩}"
  IO.println s!"    - 第306条二人竞合按40:20比例分30份: {repr (CnLaw.Semantics.CoOwnershipPreemption.allocateCompetingPreemption 30 40 20)}"
  IO.println "《民法典》第220-221/311条异议登记15日与预告登记90日失效及善意取得阻断"
  let obj100 : CnLaw.Semantics.RegistryProtectionBonaFide.ObjectionReg := ⟨some 100, none⟩
  let deal116 := CnLaw.Semantics.ObjectionRemedies.sampleDeal 116
  IO.println s!"    - 第116日过户，受让人第115日 vs 第117日才知权属记载错误，原所有权人第311条第二款请求基础: {CnLaw.Semantics.ObjectionRemedies.art311Claim deal116 ⟨some 115, none, false⟩} vs {CnLaw.Semantics.ObjectionRemedies.art311Claim deal116 ⟨some 117, none, false⟩}"
  let pn100 : CnLaw.Semantics.RegistryProtectionBonaFide.PreNoticeReg := ⟨some 50, false, some 100, none⟩
  IO.println s!"    - 异议登记(第100日未起诉) 第115日 vs 第116日有效: {CnLaw.Semantics.RegistryProtectionBonaFide.isObjectionValid obj100 115} vs {CnLaw.Semantics.RegistryProtectionBonaFide.isObjectionValid obj100 116}"
  IO.println s!"    - 预告登记(第100日可本登) 第190日 vs 第191日有效: {CnLaw.Semantics.RegistryProtectionBonaFide.isPreNoticeValid pn100 190} vs {CnLaw.Semantics.RegistryProtectionBonaFide.isPreNoticeValid pn100 191}"
  IO.println "《民法典》第311-312/317-318条动产善意取得、遗失物2年回复与1年归国家"
  let lpBase : CnLaw.Semantics.LostPropertyAcquisition.MovableTransferCase :=
    { origin := .lost, contractValid := true, goodFaith := true, reasonablePrice := true, delivered := true,
      viaAuctionOrLicensedDealer := true, pricePaidFen := 5_000_000,
      knownTransfereeDay := some 100, recoveryClaimDay := some 830 }
  IO.println s!"    - 拍卖行购得遗失物第830日 vs 第831日追回: {repr (CnLaw.Semantics.LostPropertyAcquisition.evaluateMovableTransfer lpBase)} vs {repr (CnLaw.Semantics.LostPropertyAcquisition.evaluateMovableTransfer { lpBase with recoveryClaimDay := some 831 })}"
  IO.println s!"    - 招领公告第100日发布，第465日 vs 第466日归属: {repr (CnLaw.Semantics.LostPropertyAcquisition.evaluatePublicNoticeEscheat (some 100) 465 false)} vs {repr (CnLaw.Semantics.LostPropertyAcquisition.evaluatePublicNoticeEscheat (some 100) 466 false)}"
  IO.println "《民法典》第401/413/419/423/428/453条流押流质清算、留置60日与最高额确定"
  IO.println s!"    - 60万债权/100万担保物含流押条款清算: {repr (CnLaw.Semantics.SecurityLiquidationAndLimits.settleWithForfeitureRule .mortgage true 60_000_000 100_000_000)}"
  IO.println s!"    - 留置权无约定非易腐第59日 vs 第60日变现: {CnLaw.Semantics.SecurityLiquidationAndLimits.canRealizeLien ⟨false, none, 59, true⟩} vs {CnLaw.Semantics.SecurityLiquidationAndLimits.canRealizeLien ⟨false, none, 60, true⟩}"
  IO.println "《民法典》第332/359/368-370/462条用益物权期限、居住权及占有1年除斥期间"
  IO.println s!"    - 居住权(第100日) vs 抵押权(第200日/第50日): {repr (CnLaw.Semantics.UsufructHabitationPossession.compareHabitationAndMortgage (some 100) (some 200))} / {repr (CnLaw.Semantics.UsufructHabitationPossession.compareHabitationAndMortgage (some 100) (some 50))}"
  IO.println s!"    - 第462条占有返还第365日 vs 第366日(含100日中止主张): {CnLaw.Semantics.UsufructHabitationPossession.isPossessionRecoveryAlive 100 (some 465) 0} vs {CnLaw.Semantics.UsufructHabitationPossession.isPossessionRecoveryAlive 100 (some 466) 100}"
  IO.println "《民法典》第1134-1140条六类遗嘱形式要件、打印遗嘱逐页签名与口头遗嘱失效"
  let wOk : CnLaw.Semantics.WillFormalityRequirements.WitnessCandidate := ⟨false, false, false⟩
  let dtOk : CnLaw.Semantics.WillFormalityRequirements.WillDate := ⟨some 2026, some 12, some 11⟩
  let pOk : CnLaw.Semantics.WillFormalityRequirements.PrintedPageRecord := ⟨true, 2, dtOk⟩
  let pBad : CnLaw.Semantics.WillFormalityRequirements.PrintedPageRecord := ⟨false, 2, dtOk⟩
  IO.println s!"    - 第1136条打印遗嘱第2页缺签名 vs 全3页齐全: {CnLaw.Semantics.WillFormalityRequirements.isFormallyValidWill (.printed [wOk, wOk] [pOk, pBad, pOk])} vs {CnLaw.Semantics.WillFormalityRequirements.isFormallyValidWill (.printed [wOk, wOk] [pOk, pOk, pOk])}"
  IO.println s!"    - 第1138条口头遗嘱危急消除且能改立 vs 危急消除仍无能力改立: {CnLaw.Semantics.WillFormalityRequirements.isFormallyValidWill (.oral true [wOk, wOk] true true)} vs {CnLaw.Semantics.WillFormalityRequirements.isFormallyValidWill (.oral true [wOk, wOk] true false)}"
  IO.println "《民法典》第686-702条保证方式推定、保证期间180日断崖与主合同变动"
  IO.println s!"    - 第686条无约定/约定不明默认方式: {repr (CnLaw.Semantics.SuretyshipContract.resolveGuaranteeMode .noneOrUnclear)}"
  IO.println s!"    - 解释第32条「直至本息还清为止」第280日 vs 第281日: {repr (CnLaw.Semantics.SuretyshipContract.evaluateGuaranteePeriod .general (some 100) .untilPaidOff (some 280) none (some 350))} vs {repr (CnLaw.Semantics.SuretyshipContract.evaluateGuaranteePeriod .general (some 100) .untilPaidOff (some 281) none (some 350))}"
  IO.println "《民法典》第1077条离婚冷静期全Option日期模型与双30日双向边界（依第201条第1款次日起算）"
  IO.println s!"    - 第100日受理、第100日 vs 第101日 vs 第130日 vs 第131日单方撤回有效: {CnLaw.Semantics.DivorceCoolingOff.isValidUnilateralWithdrawal 100 (some 100)} / {CnLaw.Semantics.DivorceCoolingOff.isValidUnilateralWithdrawal 100 (some 101)} / {CnLaw.Semantics.DivorceCoolingOff.isValidUnilateralWithdrawal 100 (some 130)} / {CnLaw.Semantics.DivorceCoolingOff.isValidUnilateralWithdrawal 100 (some 131)}"
  IO.println s!"    - 第二段第160日 vs 第161日领证申请状态: {repr (CnLaw.Semantics.DivorceCoolingOff.evaluateDivorceCoolingOff ⟨some 100, none, some 160, true, 160⟩)} vs {repr (CnLaw.Semantics.DivorceCoolingOff.evaluateDivorceCoolingOff ⟨some 100, none, none, true, 161⟩)}"
  IO.println "《民法典》第563-566条合同解除权行使期限、通知解除与解除后果"
  IO.println s!"    - 第564条一年期第465日 vs 第466日及催告30日第231日: {repr (CnLaw.Semantics.ContractTermination.evaluateTerminationRightPeriod ⟨some 100, none, none, none, some 465⟩)} / {repr (CnLaw.Semantics.ContractTermination.evaluateTerminationRightPeriod ⟨some 100, none, none, none, some 466⟩)} / {repr (CnLaw.Semantics.ContractTermination.evaluateTerminationRightPeriod ⟨some 100, none, some 200, some 30, some 231⟩)}"
  IO.println s!"    - 第565条附宽限期未履行 vs 已履行及起诉送达确认: {repr (CnLaw.Semantics.ContractTermination.terminationEffectiveDay ⟨some 120, some 150, false, none, false⟩)} / {repr (CnLaw.Semantics.ContractTermination.terminationEffectiveDay ⟨some 120, some 150, true, none, false⟩)} / {repr (CnLaw.Semantics.ContractTermination.terminationEffectiveDay ⟨none, none, false, some 180, true⟩)}"
  IO.println "《民法典》第1079-1082条诉讼离婚分居期间、再次起诉与离婚请求权限制"
  IO.println s!"    - 第1079条分居满二年(第829 vs 830日)及判后再分居满一年(第464 vs 465日): {CnLaw.Semantics.DivorceLitigation.hasFullTwoYearSeparation (some 100) (some 829)}/{CnLaw.Semantics.DivorceLitigation.hasFullTwoYearSeparation (some 100) (some 830)} | {CnLaw.Semantics.DivorceLitigation.hasFullOneYearPostDenialSeparation (some 100) (some 464)}/{CnLaw.Semantics.DivorceLitigation.hasFullOneYearPostDenialSeparation (some 100) (some 465)}"
  IO.println s!"    - 第1082条分娩后第365/366日及终止妊娠后第180/181日限制: {CnLaw.Semantics.DivorceLitigation.isHusbandDivorceFilingBarred ⟨false, false, false, some 100, none, some 465⟩}/{CnLaw.Semantics.DivorceLitigation.isHusbandDivorceFilingBarred ⟨false, false, false, some 100, none, some 466⟩} | {CnLaw.Semantics.DivorceLitigation.isHusbandDivorceFilingBarred ⟨false, false, false, none, some 100, some 280⟩}/{CnLaw.Semantics.DivorceLitigation.isHusbandDivorceFilingBarred ⟨false, false, false, none, some 100, some 281⟩}"
  IO.println "《民法典》第538-542条及合同编通则解释第42/45条债权人撤销权"
  IO.println s!"    - 第541条一年(第565/566日)与五年截断(第1925/1926日): {repr (CnLaw.Semantics.CreditorRevocation.evaluateRevocationPeriod ⟨some 100, some 200, some 565⟩)}/{repr (CnLaw.Semantics.CreditorRevocation.evaluateRevocationPeriod ⟨some 100, some 200, some 566⟩)} | {repr (CnLaw.Semantics.CreditorRevocation.evaluateRevocationPeriod ⟨some 100, some 1800, some 1925⟩)}/{repr (CnLaw.Semantics.CreditorRevocation.evaluateRevocationPeriod ⟨some 100, some 1800, some 1926⟩)}"
  IO.println s!"    - 解释第42条70%低价(699/700)与130%高价(1300/1301): {CnLaw.Semantics.CreditorRevocation.isUnreasonablyLowPrice 699 1000}/{CnLaw.Semantics.CreditorRevocation.isUnreasonablyLowPrice 700 1000} | {CnLaw.Semantics.CreditorRevocation.isUnreasonablyHighPrice 1300 1000}/{CnLaw.Semantics.CreditorRevocation.isUnreasonablyHighPrice 1301 1000}"
  IO.println "《民法典》第527-528条不安抗辩权状态机与宽限期边界"
  IO.println s!"    - 无确切证据中止 vs 有效中止未通知 vs 提供担保: {repr (CnLaw.Semantics.InsecurityDefense.evaluateInsecurityDefense ⟨true, false, some .severeBusinessDeterioration, true, some 100, true, false, false, some 30, some 110⟩)} / {repr (CnLaw.Semantics.InsecurityDefense.evaluateInsecurityDefense ⟨true, true, some .assetTransferOrCapitalFlight, true, some 100, false, false, false, some 30, some 110⟩)} / {repr (CnLaw.Semantics.InsecurityDefense.evaluateInsecurityDefense ⟨true, true, some .lossOfCommercialCredit, true, some 100, true, true, false, some 30, some 110⟩)}"
  IO.println s!"    - 宽限期第130日 vs 第131日及宽限期none: {repr (CnLaw.Semantics.InsecurityDefense.evaluateInsecurityDefense ⟨true, true, some .otherLossOfPerformanceCapacity, true, some 100, true, false, false, some 30, some 130⟩)} / {repr (CnLaw.Semantics.InsecurityDefense.evaluateInsecurityDefense ⟨true, true, some .otherLossOfPerformanceCapacity, true, some 100, true, false, false, some 30, some 131⟩)} / {repr (CnLaw.Semantics.InsecurityDefense.evaluateInsecurityDefense ⟨true, true, some .severeBusinessDeterioration, true, some 100, true, false, false, none, some 200⟩)}"
  IO.println "《民法典》第620-623条买卖合同检验期间、质量保证期与签收单推定"
  IO.println s!"    - 第621条二年(第830 vs 831日)及3年质保期替代(第831/1196日)(发现日与合理期限已知且不构成限制): {repr (CnLaw.Semantics.SaleInspectionPeriod.evaluateInspectionNotice ⟨some 100, some 800, some 830, none, false, none, none, some 60, false, .latent⟩)}/{repr (CnLaw.Semantics.SaleInspectionPeriod.evaluateInspectionNotice ⟨some 100, some 800, some 831, none, false, none, none, some 60, false, .latent⟩)} | {repr (CnLaw.Semantics.SaleInspectionPeriod.evaluateInspectionNotice ⟨some 100, some 800, some 831, none, false, some 1095, none, some 400, false, .latent⟩)}/{repr (CnLaw.Semantics.SaleInspectionPeriod.evaluateInspectionNotice ⟨some 100, some 800, some 1196, none, false, some 1095, none, some 400, false, .latent⟩)}"
  IO.println s!"    - 第621条合理期限(第0日收货/第10日发现/第100日通知; 合理期限30日/未认定/90日)及发现日未查明: {repr (CnLaw.Semantics.SaleInspectionPeriod.evaluateInspectionNotice ⟨some 0, some 10, some 100, none, false, none, none, some 30, false, .latent⟩)}/{repr (CnLaw.Semantics.SaleInspectionPeriod.evaluateInspectionNotice ⟨some 0, some 10, some 100, none, false, none, none, none, false, .latent⟩)}/{repr (CnLaw.Semantics.SaleInspectionPeriod.evaluateInspectionNotice ⟨some 0, some 10, some 100, none, false, none, none, some 90, false, .latent⟩)} | {repr (CnLaw.Semantics.SaleInspectionPeriod.evaluateInspectionNotice ⟨some 0, none, some 100, none, false, none, none, some 30, false, .latent⟩)}"
  IO.println s!"    - 第622条过短约定(外观vs隐蔽)及第623条签收单推定(无/有相反证据): {repr (CnLaw.Semantics.SaleInspectionPeriod.evaluateInspectionNotice ⟨some 100, none, some 111, some 10, true, none, none, none, false, .apparent⟩)}/{repr (CnLaw.Semantics.SaleInspectionPeriod.evaluateInspectionNotice ⟨some 100, some 105, some 111, some 10, true, none, none, some 30, false, .latent⟩)} | {CnLaw.Semantics.SaleInspectionPeriod.receiptPresumesApparentInspection true true false}/{CnLaw.Semantics.SaleInspectionPeriod.receiptPresumesApparentInspection true true true}"
  IO.println "《民法典》第807条及施工合同解释一建设工程价款优先受偿权"
  IO.println s!"    - 解释一第41条18个月(第640 vs 641日)与合理期限200日(第300 vs 301日): {repr (CnLaw.Semantics.ConstructionPricePriority.evaluateConstructionPriority ⟨true, false, true, true, false, false, some 100, none, some 640⟩)}/{repr (CnLaw.Semantics.ConstructionPricePriority.evaluateConstructionPriority ⟨true, false, true, true, false, false, some 100, none, some 641⟩)} | {repr (CnLaw.Semantics.ConstructionPricePriority.evaluateConstructionPriority ⟨true, false, true, true, false, false, some 100, some 200, some 300⟩)}/{repr (CnLaw.Semantics.ConstructionPricePriority.evaluateConstructionPriority ⟨true, false, true, true, false, false, some 100, some 200, some 301⟩)}"
  IO.println s!"    - 解释一第36条1000万变价款顺位分配(承包人600/抵押500/普通300): {repr (CnLaw.Semantics.ConstructionPricePriority.allocateConstructionProceeds 1000 600 500 300)}"
  IO.println "《民法典》第1213/1217条机动车交通事故三层赔偿顺位与好意同乘"
  IO.println s!"    - 第1213条80万损害(交强20万+商业50万) vs 45万无商业险: {repr (CnLaw.Semantics.TrafficCompensationOrder.allocateThreeTierCompensation true 800000 200000 (some 500000))} / {repr (CnLaw.Semantics.TrafficCompensationOrder.allocateThreeTierCompensation true 450000 200000 none)}"
  IO.println s!"    - 第1217条好意同乘减责(一般过失 vs 故意/重大过失 vs 营运): {CnLaw.Semantics.TrafficCompensationOrder.shouldReduceGratuitousRideLiability ⟨true, true, true, false⟩} / {CnLaw.Semantics.TrafficCompensationOrder.shouldReduceGratuitousRideLiability ⟨true, true, true, true⟩} / {CnLaw.Semantics.TrafficCompensationOrder.shouldReduceGratuitousRideLiability ⟨false, true, true, false⟩}"
  IO.println "《民法典》第1176/1198/1217条：自甘风险、安全保障义务与好意同乘"
  IO.println s!"    - 自愿参加风险文体活动、因其他参加者受损且无故意/重大过失: {repr (CnLaw.Semantics.TortLiabilityBoundaries.selfRiskParticipantOutcome true true true false false)}"
  IO.println s!"    - 同上但其他参加者有重大过失: {repr (CnLaw.Semantics.TortLiabilityBoundaries.selfRiskParticipantOutcome true true true false true)}"
  IO.println s!"    - 第三人造成损害且经营者未尽安全保障义务: {repr (CnLaw.Semantics.TortLiabilityBoundaries.safetyObligationOutcome true true true true true)}"
  IO.println s!"    - 非营运、无偿搭乘、机动车一方责任且无故意/重大过失: {repr (CnLaw.Semantics.TortLiabilityBoundaries.goodSamaritanRideOutcome true true true true false false)}"
  IO.println s!"    - 同上但机动车使用人有重大过失: {repr (CnLaw.Semantics.TortLiabilityBoundaries.goodSamaritanRideOutcome true true true true false true)}"
  IO.println "企业职工基本养老保险病残津贴：距法定退休年龄五年的计发边界"
  let c := CnLaw.Semantics.DisabilityAllowance.boundaryExample
  let describeBasis : Option CnLaw.Semantics.DisabilityAllowance.Basis → String
    | some .foundationPension => "基础养老金办法"
    | some .basicPension => "基本养老金办法"
    | none => "不在核验范围"
  for remaining in [61, 60, 59] do
    let d := CnLaw.Semantics.DisabilityAllowance.continued c true remaining
    let calculation := describeBasis (d.map (·.calculationBasis))
    let payment := describeBasis (d.map (·.paymentBasisThisMonth))
    let note := if d == some .recalculateAtFiveYears then "（本月重新核算）" else ""
    IO.println s!"    - 剩余 {remaining} 月：核算依据 {calculation}{note}，当月发放依据 {payment}"
  showSocialInsuranceExamples
  showMedicalLeave
  showShanghaiTransitionalPension
  showBreastfeedingProtection
  IO.println "《民法典》第641-643条所有权保留买卖：登记对抗、取回事由与75%悬崖、回赎与再出卖清算"
  IO.println s!"    - 第641条登记对抗(未登记×善意 / 已登记×善意 / 未登记×恶意): {repr (CnLaw.Semantics.RetentionOfTitleSale.canOpposeThirdParty false true)} / {repr (CnLaw.Semantics.RetentionOfTitleSale.canOpposeThirdParty true true)} / {repr (CnLaw.Semantics.RetentionOfTitleSale.canOpposeThirdParty false false)}"
  IO.println s!"    - 买卖合同解释第26条75%悬崖(总价100万, 已付749999 / 750000 / 750001): {repr (CnLaw.Semantics.RetentionOfTitleSale.retrievalBarredBy75Percent 749999 1000000)} / {repr (CnLaw.Semantics.RetentionOfTitleSale.retrievalBarredBy75Percent 750000 1000000)} / {repr (CnLaw.Semantics.RetentionOfTitleSale.retrievalBarredBy75Percent 750001 1000000)}"
  IO.println s!"    - 第642条第2款协商路径(协商成功 / 协商不成): {repr (CnLaw.Semantics.RetentionOfTitleSale.retrievalChoice false)} / {repr (CnLaw.Semantics.RetentionOfTitleSale.retrievalChoice true)}"
  IO.println s!"    - 第643条清算(再卖80万,未付30万,费用2万 / 再卖30万,未付40万,费用2万): {repr (CnLaw.Semantics.RetentionOfTitleSale.liquidateResale 800000 300000 20000)} / {repr (CnLaw.Semantics.RetentionOfTitleSale.liquidateResale 300000 400000 20000)}"
  IO.println "《人身损害赔偿解释》第12/14/15/17条残疾死亡赔偿金分段、丧葬费与被扶养人生活费"
  IO.println s!"    - 年限悬崖 59/60/61/74/75/76 岁: {CnLaw.Semantics.PersonalInjuryDamages.compensationYears 59}/{CnLaw.Semantics.PersonalInjuryDamages.compensationYears 60}/{CnLaw.Semantics.PersonalInjuryDamages.compensationYears 61}/{CnLaw.Semantics.PersonalInjuryDamages.compensationYears 74}/{CnLaw.Semantics.PersonalInjuryDamages.compensationYears 75}/{CnLaw.Semantics.PersonalInjuryDamages.compensationYears 76} 年"
  IO.println s!"    - 死亡赔偿金(收入4万, 61 岁/75 岁): {repr (CnLaw.Semantics.PersonalInjuryDamages.deathCompensation 40000 61)} / {repr (CnLaw.Semantics.PersonalInjuryDamages.deathCompensation 40000 75)}"
  IO.println s!"    - 丧葬费(月工资 5000): {CnLaw.Semantics.PersonalInjuryDamages.funeralExpenses 5000}; 被扶养人(消费 2.5 万, 10 岁未成年/68 岁成年/68 岁不符合): {repr (CnLaw.Semantics.PersonalInjuryDamages.dependentLifeSupportAmount 25000 false 10)} / {repr (CnLaw.Semantics.PersonalInjuryDamages.dependentLifeSupportAmount 25000 true 68)} / {repr (CnLaw.Semantics.PersonalInjuryDamages.dependentLifeSupportAmount 25000 false 68)}"
  IO.println "《行政处罚法》第29/36/37条追责时效分档、一事不再罚款与从旧兼从轻"
  IO.println s!"    - 第36条二年期悬崖(发生日100): 830日={repr (CnLaw.Semantics.AdministrativePenaltyLimitation.limitationVerdict false false false 100 830)} / 831日={repr (CnLaw.Semantics.AdministrativePenaltyLimitation.limitationVerdict false false false 100 831)} / 1000日={repr (CnLaw.Semantics.AdministrativePenaltyLimitation.limitationVerdict false false false 100 1000)}"
  IO.println s!"    - 第36条五年档悬崖(发生日100): 1925日={repr (CnLaw.Semantics.AdministrativePenaltyLimitation.limitationVerdict false true true 100 1925)} / 1926日={repr (CnLaw.Semantics.AdministrativePenaltyLimitation.limitationVerdict false true true 100 1926)}"
  IO.println s!"    - 第36条连续违法起算位移(发生50终了100): 830日={repr (CnLaw.Semantics.AdministrativePenaltyLimitation.limitationVerdictContinuous false false false 50 100 830)} / 831日={repr (CnLaw.Semantics.AdministrativePenaltyLimitation.limitationVerdictContinuous false false false 50 100 831)} / 781日={repr (CnLaw.Semantics.AdministrativePenaltyLimitation.limitationVerdictContinuous false false false 50 100 781)}"
  IO.println s!"    - 第29条一事不再罚款孰高: {repr (CnLaw.Semantics.AdministrativePenaltyLimitation.highestFine 3000 1000)} / 第37条从旧兼从轻: 新较轻={repr (CnLaw.Semantics.AdministrativePenaltyLimitation.applicableRule true 3000 (some 1000))} / 等额={repr (CnLaw.Semantics.AdministrativePenaltyLimitation.applicableRule true 3000 (some 3000))} / 新不认为违法={repr (CnLaw.Semantics.AdministrativePenaltyLimitation.applicableRule true 3000 none)}"
  IO.println "《工伤保险条例》第十五条第一款第（一）项48小时视同工伤悬崖与第十四条第（六）项上下班途中三要素"
  IO.println s!"    - 突发疾病死亡时点47:59/48:00整/48:01/抢救中未死亡: {CnLaw.Semantics.WorkInjuryFortyEightHours.deemedSuddenIllness .suddenIllness ⟨true, true, some 2879⟩}/{CnLaw.Semantics.WorkInjuryFortyEightHours.deemedSuddenIllness .suddenIllness ⟨true, true, some 2880⟩}/{CnLaw.Semantics.WorkInjuryFortyEightHours.deemedSuddenIllness .suddenIllness ⟨true, true, some 2881⟩}/{CnLaw.Semantics.WorkInjuryFortyEightHours.deemedSuddenIllness .suddenIllness ⟨true, true, none⟩}"
  IO.println s!"    - 上下班途中三要素(法释第六条四情形全真 vs 缺合理时间 vs 缺合理路线 vs 缺非本人主要责任): {CnLaw.Semantics.WorkInjuryFortyEightHours.recognizedCommuteAccident .commuteAccident ⟨.homeDormitory, true, true, true, true⟩}/{CnLaw.Semantics.WorkInjuryFortyEightHours.recognizedCommuteAccident .commuteAccident ⟨.homeDormitory, false, true, true, true⟩}/{CnLaw.Semantics.WorkInjuryFortyEightHours.recognizedCommuteAccident .commuteAccident ⟨.homeDormitory, true, false, true, true⟩}/{CnLaw.Semantics.WorkInjuryFortyEightHours.recognizedCommuteAccident .commuteAccident ⟨.homeDormitory, true, true, true, false⟩}"
  IO.println s!"    - 双轨结论(突发疾病轨视同 vs 通勤事故轨认定 vs 故意犯罪排除): {repr (CnLaw.Semantics.WorkInjuryFortyEightHours.concludeWorkInjury ⟨.suddenIllness, ⟨true, true, some 2880⟩, ⟨.homeDormitory, true, true, true, true⟩, false⟩)} / {repr (CnLaw.Semantics.WorkInjuryFortyEightHours.concludeWorkInjury ⟨.commuteAccident, ⟨false, false, none⟩, ⟨.homeDormitory, true, true, true, true⟩, false⟩)} / {repr (CnLaw.Semantics.WorkInjuryFortyEightHours.concludeWorkInjury ⟨.suddenIllness, ⟨true, true, some 2880⟩, ⟨.homeDormitory, true, true, true, true⟩, true⟩)}"
  IO.println "《民法典》第634条分期付款买卖五分之一解除悬崖、催告规则与双选择权"
  IO.println s!"    - 五分之一悬崖(总价100万, 到期未付19.9999万 vs 20万, 催告后第130日): {repr (CnLaw.Semantics.InstallmentSaleTermination.electSellerRemedy 199999 1000000 true 100 (some 30) 130 .terminate)} / {repr (CnLaw.Semantics.InstallmentSaleTermination.electSellerRemedy 200000 1000000 true 100 (some 30) 130 .terminate)}"
  IO.println s!"    - 合理期限边界(第129日 vs 第130日 vs 期限none): {repr (CnLaw.Semantics.InstallmentSaleTermination.electSellerRemedy 200000 1000000 true 100 (some 30) 129 .demandAll)} / {repr (CnLaw.Semantics.InstallmentSaleTermination.electSellerRemedy 200000 1000000 true 100 (some 30) 130 .demandAll)} / {repr (CnLaw.Semantics.InstallmentSaleTermination.electSellerRemedy 200000 1000000 true 100 none 200 .demandAll)}"
  IO.println s!"    - 加速到期(已付60万→请求40万) vs 解除(使用费12万) vs 解除未主张使用费: {repr (CnLaw.Semantics.InstallmentSaleTermination.exerciseDualRemedy true (some .demandAll) 1000000 600000 (some 120000))} / {repr (CnLaw.Semantics.InstallmentSaleTermination.exerciseDualRemedy true (some .terminate) 1000000 600000 (some 120000))} / {repr (CnLaw.Semantics.InstallmentSaleTermination.exerciseDualRemedy true (some .terminate) 1000000 600000 none)}"
  CnLaw.Semantics.InstallmentRefund.demoOutput
  IO.println "《民法典》第570-574条提存成立、通知义务、风险负担与领取权五年悬崖"
  IO.println s!"    - 第570条情形(一)难以履行 vs 无难以履行 vs 无法定情形: {CnLaw.Semantics.PerformanceDeposit.mayDeposit ⟨true, false, false, false, true⟩} / {CnLaw.Semantics.PerformanceDeposit.mayDeposit ⟨true, false, false, false, false⟩} / {CnLaw.Semantics.PerformanceDeposit.mayDeposit ⟨false, false, false, false, true⟩}"
  IO.println s!"    - 第570条变卖价款80000提存 vs 未提存价款(none): {repr (CnLaw.Semantics.PerformanceDeposit.proceedsDeposited ⟨true, false, some 80000⟩)} / {repr (CnLaw.Semantics.PerformanceDeposit.proceedsDeposited ⟨true, true, none⟩)}"
  IO.println s!"    - 第571条交付第10日: 第9日 vs 第10日视为交付生效: {CnLaw.Semantics.PerformanceDeposit.deemedDeliveryEffective ⟨true, 10⟩ 9} / {CnLaw.Semantics.PerformanceDeposit.deemedDeliveryEffective ⟨true, 10⟩ 10}"
  IO.println s!"    - 第573条风险承担: 第9日债务人 vs 第10日债权人 vs 未交付: {repr (CnLaw.Semantics.PerformanceDeposit.riskBearerAt ⟨true, 10⟩ 9)} / {repr (CnLaw.Semantics.PerformanceDeposit.riskBearerAt ⟨true, 10⟩ 10)} / {repr (CnLaw.Semantics.PerformanceDeposit.riskBearerAt ⟨false, 10⟩ 2000)}"
  IO.println s!"    - 第574条拒绝领取(未履行未担保) vs 已担保第1826日领取: {repr (CnLaw.Semantics.PerformanceDeposit.creditorMayWithdraw ⟨true, false, false⟩ 0 1826)} / {repr (CnLaw.Semantics.PerformanceDeposit.creditorMayWithdraw ⟨true, false, true⟩ 0 1826)} | 五年悬崖第1826 vs 第1827日: {CnLaw.Semantics.PerformanceDeposit.claimRightAlive 0 1826} / {CnLaw.Semantics.PerformanceDeposit.claimRightAlive 0 1827}"
  IO.println s!"    - 第574条书面放弃+负担费用取回 vs 未负担费用: {repr (CnLaw.Semantics.PerformanceDeposit.debtorMayRetrieve ⟨false, true, true, true⟩)} / {repr (CnLaw.Semantics.PerformanceDeposit.debtorMayRetrieve ⟨false, true, true, false⟩)}"
  CnLaw.Semantics.ShenzhenWagePayment.demoOutput
  showCivilDemos

open CnLaw.Semantics.OnlineAuctionPrice CnLaw.Semantics.OnlineAuctionNotice
  CnLaw.Semantics.OnlineAuctionDeposit in
private def showOnlineAuctionChecks : IO Unit := do
  IO.println s!"网络司法拍卖（分）· 评估价100万元首拍下限 {minimumFirstPrice 100000000}，前价70万元再拍下限 {minimumRepeatPrice 70000000}"
  IO.println s!"动产公告提前日数 · 首拍 {firstNoticeDays .movable}，再拍 {repeatNoticeDays .movable}"
  let holder := assessRecipient 10 ⟨.knownPreemptionHolder, false,
    some ⟨.written, some 7⟩, none, .didNotParticipate⟩
  IO.println s!"公告前三日获通知的优先购买权人未参拍 · {repr holder.preemption}"
  let due := assessDeposit (some 100000000) 10000000 (.enforcementApplicant (some 6000000))
  IO.println s!"起拍100万元、保证金10万元、申请执行人债权6万元 · {repr due}"
  let clock : AuctionClock := ⟨some 36000, some 36300⟩
  let release := disposition .soldOtherBidder .frozenByProvider clock
  let transfer := disposition .soldBuyer .frozenByProvider clock
  IO.println s!"次日10时05分 · 其他竞买人解冻 {repr (checkDepositDisposition release (some 122700))}，买受人划转 {repr (checkDepositDisposition transfer (some 122700))}"

private def showSmePayments : IO Unit := do
  let scope := SmePayment.classifyScope .ordinary .agencyOrInstitution .sme
  let term := SmePayment.checkPaymentTerms scope .absent .noAgreement (.delivery (some 100))
  let balance := SmeBalance.assessBalance
    [⟨80000000, .undisputed (some true) (some 30000000)⟩, ⟨20000000, .disputed (some true)⟩]
  let request : SmeFinancing.FinancingCase := ⟨⟨1, 1, 1⟩, some 100, 131, true⟩
  let confirmation := SmeFinancing.assess request some [⟨request.key, some 130⟩]
  let interest := SmeInterest.assess .ordinary (some 10000000) (some 10) .absent none
  let transfer := SmeComplaint.assessTransfer ⟨some, some⟩ (.accepted (.occurred 10))
  IO.println "《保障中小企业款项支付条例》单项核验（例中无顺延，转交期内每日均为工作日）"
  IO.println s!"  机关无另约的起算日与期限 {repr term}，无争议到期余额（分）{repr balance}"
  IO.println s!"  第30日确权 {repr confirmation}，第10个工作日转交 {repr transfer}"
  IO.println s!"  10万元迟延10日，未约定利率（单位为万分之一分）{repr interest}"

def main : IO Unit := do
  CnLaw.Semantics.CustodyTransfer.demoOutput
  CnLaw.Semantics.MandateDirectBinding.demoOutput
  CnLaw.Semantics.CommissionDeposit.demoOutput
  CnLaw.Semantics.SalePaymentPlace.demo
  CnLaw.Semantics.SafePowerSupply.demoOutput
  CnLaw.Semantics.LoanRepaymentTerm.demoOutput
  CnLaw.Semantics.TenantDeath.demoOutput
  CnLaw.Semantics.WorkChangeLoss.demoOutput
  CnLaw.Semantics.SalePaymentTime.demoOutput
  CnLaw.Semantics.LoanUseSupervision.demoOutput
  showCoreReport
  showProcurementPanel
  showMaternityLeave
  showOnlineAuctionChecks
  showSmePayments
  showPersonalPensionRecontribution
  showSocialRegistration
  showWageSuccession
  showOccupationalAnnuityTransfer
  showWageAccountClosure
  showShanghaiResidentPensionIncrease
  IO.println s!"医保基金监管条例第30条第2款，排除骗保后的垫付额与手工报销额（分） {repr CnLaw.Semantics.MedicalFundInvestigation.exampleResult}"
  showWageBankGuarantee
  showShenzhenStoppage
  showEnterpriseAnnuityTermination
  showShanghaiCollectiveCredit
  showShenzhenRestPay
  showShenzhenWageRecipient
  CnLaw.Semantics.ShenzhenWitnessPay.demoOutput
  CnLaw.Semantics.BasicPensionFees.demoOutput
  CnLaw.Semantics.UnionPaymentOrder.demoOutput
  IO.println s!"工会法第十一条（100 名职工）：24 名会员可选举 1 名组织员 {Semantics.TradeUnionCommittee.listedOption 100 24 (.elect 1)}，25 名会员应建委 {Semantics.TradeUnionCommittee.regime 100 25 == some .committeeRequired}"
  showTradeUnionFunds
  CnLaw.Semantics.HumanResourceServices.demoOutput
  dependentChildDemo
  CnLaw.Semantics.UnionTransfer.demoOutput
  IO.println s!"工会法第53条第（一）项，年收入12万元、期间应得报酬3万元，备选责令（分）{repr CnLaw.Semantics.TradeUnionRemedies.participationExample}"
  CnLaw.Semantics.LaborRefusal.demoOutput
  showArbitrationPanel
  CnLaw.Semantics.LaborSetAsideReview.demoOutput
  CnLaw.Semantics.PublicPost.demoOutput
  CnLaw.Semantics.LaborCourtVenue.demoOutput
  showShanghaiCareFunding
  showFirstStartupSubsidy
  CnLaw.Semantics.EmploymentTraining.demoOutput
  CnLaw.Semantics.EmploymentSubsidy.demoOutput
  CnLaw.Semantics.MigrantWageListing.demoOutput
  showShanghaiCarePayment
  showShanghaiCareEligibility
  showPersonalPensionOpening
  CnLaw.Semantics.SocialRecordTransfer.demoOutput
  CnLaw.Semantics.UnemploymentContributions.demoOutput
  CnLaw.Semantics.MedicalDesignation.demoOutput
  CnLaw.Semantics.MedicalDesignationIntake.demoOutput
  CnLaw.Semantics.HousingFundWithdrawal.demoOutput
  CnLaw.Semantics.MedicalAgreement.demoOutput
  CnLaw.Semantics.HousingProvidentRelief.demoOutput
  CnLaw.Semantics.RetirementEngagement.demoOutput
  CnLaw.Semantics.InstitutionRetirement.demoOutput
  CnLaw.Semantics.InstitutionDiscipline.demoOutput
  showGuangdongInjuryExit
  showFundReportClock
  CnLaw.Semantics.CivilRecusal.demoOutput
  CnLaw.Semantics.SmallClaims.demoOutput
  CnLaw.Semantics.BeijingFundReward.demoOutput
  CnLaw.Semantics.InstitutionDisciplinePay.demoOutput
  CnLaw.Semantics.CriminalEvidence.demoOutput
  CnLaw.Semantics.HousingConsumer.demoOutput
  showCompanyAssistance
  CnLaw.Semantics.DirectAdminFiling.demoOutput
  CnLaw.Semantics.CompanyLaw.Absorption.demoOutput
  CnLaw.Semantics.CompanyLaw.ResolutionRemedies.demoOutput
  CnLaw.Semantics.AdminLitigationEvidence.demoOutput
  showPaymentOrderClaims
  showSpousalProperty
  showCriminalDiscontinuation
  CnLaw.Semantics.LicenseIntake.demoOutput
  CnLaw.Semantics.SubstitutePerformance.demoOutput
  CnLaw.Semantics.NssfAdmission.demoOutput
  CnLaw.Semantics.MortgageTransfer.demoOutput
  CnLaw.Semantics.MortgageProceeds.demoOutput
  CnLaw.Semantics.CoOwnershipPartition.demoOutput
  CnLaw.Semantics.CommonIncome.demoOutput
  CnLaw.Semantics.LostBillNotice.demoOutput
  CnLaw.Semantics.CourtMediation.demoOutput
  showBankruptcyCompromise
  CnLaw.Semantics.Bankruptcy.PaymentAvoidance.demoOutput
  CnLaw.Semantics.EnforcementObjection.demoOutput
  CnLaw.Semantics.InsuranceDisclosure.demoOutput
  CnLaw.Semantics.InsuranceSubrogation.demoOutput
  CnLaw.Semantics.MarketDominance.demoOutput
  CnLaw.Semantics.CivilAdvanceExecution.demoOutput
  CnLaw.Semantics.CourtFees.demoOutput
  CnLaw.Semantics.CriminalProbation.demoOutput
  CnLaw.Semantics.ExtraditionReview.demoOutput
  CnLaw.Semantics.ReconsiderationHearing.demoOutput
  CnLaw.Semantics.PenaltyHearing.demoOutput
  CnLaw.Semantics.AuctionCommission.demoOutput
  CnLaw.Semantics.ECommercePlatform.demoOutput
  CnLaw.Semantics.EmploymentWork.demoOutput
  CnLaw.Semantics.AutomatedDecision.demoOutput
  showPensionOverpaymentRecovery
  showPersonalPensionTax
  printLaborInspectionPeriod
  showBeijingFlexiblePension
  showBeijingPensionAdjustment
  showForeignWorkerRegistration
  IO.println s!"《社会保险经办条例》第20条 同日收件、材料齐全，第11个工作日仍未办结，是否超期（特殊情况手工报销、参保人生育津贴）{repr (CnLaw.Semantics.MaternityDeadline.comparePending 10)}"
  showShenzhenBonus
  showSocialInsuranceFundFraud
  showShenzhenSickPay
  showTrainingSubsidy
  showMedicalFundConsent
  showMedicalProxyPurchase
  showShanghaiResidentPensionDeath
  showInstitutionProbation
  showShanghaiResidentPensionTransfer
  showPublicInstitutionRetirement
  showWageGuarantee
  showPublicInstitutionAbsence
  showInstitutionAssessment
  showLaborInspectionInvestigation
  showIllegalEmploymentCompensation
  IO.println s!"《社会保险经办条例》第31条 缺乏依据的证明要求（甲有行政法规依据，乙仅有内部清单）{repr CnLaw.Semantics.SocialInsuranceProof.demo}"
  CnLaw.Semantics.PensionFundReserves.demoOutput
  showPensionFutures
  showEnterpriseAnnuityCouncil
  CnLaw.Semantics.BillActs.demoOutput
  CnLaw.Semantics.BillDates.demoOutput
  CnLaw.Semantics.BillRecourse.demoOutput
  showSocialInsuranceArrears
  CnLaw.Semantics.UnforeseeableDamagesCap.demoOutput
  CnLaw.Semantics.MultipleSales.demoOutput
  CnLaw.Semantics.VictimChoiceElection.demoOutput
  CnLaw.Semantics.ForceMajeureExemption.demoOutput
  CnLaw.Semantics.GoodSamaritanImmunity.demoOutput
  CnLaw.Semantics.PrescriptionSuspensionWindow.demoOutput
  CnLaw.Semantics.PrescriptionEnumLists.demoOutput
  CnLaw.Semantics.PrescriptionSpecialStart.demoOutput
  CnLaw.Semantics.PeriodEndDayAdjust.demoOutput
  CnLaw.Semantics.WarehousePickup.demoOutput
  CnLaw.Semantics.GiftDefect.demoOutput
  CnLaw.Semantics.LeaseRepair.demoOutput
  CnLaw.Semantics.RouteFreight.demoOutput
  CnLaw.Semantics.ConsignorInstructions.demoOutput
  CnLaw.Semantics.JointPatent.demoOutput
  CnLaw.Semantics.DevelopmentSecret.demoOutput
  CnLaw.Semantics.ConsultingOutcome.demoOutput
  CnLaw.Semantics.CustodyCollection.demoOutput
  CnLaw.Semantics.FirstPurchaseRightLease.demoOutput
  CnLaw.Semantics.LeaseCasualty.demoOutput
  CnLaw.Semantics.RentArrearsTermination.demoOutput
  CnLaw.Semantics.LoanInterestStructure.demoOutput
  CnLaw.Semantics.SaleFruits.demoOutput
  CnLaw.Semantics.MandateTermination.demoOutput
  CnLaw.Semantics.CoOwnerTerminatePropertyMgmt.demoOutput
  CnLaw.Semantics.SaleExcess.demoOutput
  CnLaw.Semantics.PowerInterruption.demoOutput
  CnLaw.Semantics.WorkAssistance.demoOutput
  CnLaw.Semantics.WorkDeliveryFee.demoOutput
  CnLaw.Semantics.PassengerDisruption.demoOutput
  CnLaw.Semantics.MandateAdvance.demoOutput
  CnLaw.Semantics.PropertyFeeCollection.demoOutput
  CnLaw.Semantics.CommissionPrice.demoOutput
  CnLaw.Semantics.BrokerRemuneration.demoOutput
  CnLaw.Semantics.PartnershipRecourse.demoOutput
  CnLaw.Semantics.BrokerJumpClause.demoOutput
  CnLaw.Semantics.TenderAmounts.demoOutput
  CnLaw.Semantics.TenderSecurityReturn.demoOutput
  CnLaw.Semantics.TenderConsortia.demoOutput
  CnLaw.Semantics.TenderOpening.demoOutput
  CnLaw.Semantics.TenderComplaint.demoOutput
  CnLaw.Semantics.ProcurementAdditions.demoOutput
  CnLaw.Semantics.ProcurementSameBrand.demoOutput
  CnLaw.Semantics.ProcurementChallenge.demoOutput
  CnLaw.Semantics.ProcurementComplaint.demoOutput
  CnLaw.Semantics.ConcealedIllnessMarriage.demoOutput
  CnLaw.Semantics.CustodyAgePrinciples.demoOutput
  CnLaw.Semantics.ParentalHomePurchase.demoOutput
  CnLaw.Semantics.MortgageRepayCompensation.demoOutput
  CnLaw.Semantics.ChildSupportRatio.demoOutput
  CnLaw.Semantics.DivorceDamagesList.demoOutput
  CnLaw.Semantics.HiddenCommonPropertyPenalty.demoOutput
  CnLaw.Semantics.ReservedShareHeirs.demoOutput
  CnLaw.Semantics.EstatePartitionFirst.demoOutput
  CnLaw.Semantics.GuardianLiabilityStructure.demoOutput
  CnLaw.Semantics.EmployerLiabilityMatrix.demoOutput
  CnLaw.Semantics.OnlineInfringeNoticeLoop.demoOutput
  CnLaw.Semantics.SchoolLiabilityDualTrack.demoOutput
  CnLaw.Semantics.ProductDefect.demoOutput
  CnLaw.Semantics.MedicalThreeImmunities.demoOutput
  CnLaw.Semantics.EnvironmentalThreeImmunities.demoOutput
  CnLaw.Semantics.AnimalLiabilityLadder.demoOutput
  CnLaw.Semantics.HighAltitudeThrowingLayers.demoOutput
  CnLaw.Semantics.OvertimeHoursCap.demoOutput
  CnLaw.Semantics.DivorceEconomicAid.demoOutput
  CnLaw.Semantics.TestamentaryBequestDiscretion.demoOutput
  CnLaw.Semantics.PensionFifteenYearThreshold.demoOutput
  CnLaw.Semantics.EstateAdministrator.demoOutput
  CnLaw.Semantics.MoralDamages.demoOutput
  CnLaw.Semantics.ReputationNewsDefense.demoOutput
  CnLaw.Semantics.AcceptanceLateChangeRules.demoOutput
  CnLaw.Semantics.RiskTransferDelivery.demoOutput
  CnLaw.Semantics.TrialSaleRules.demoOutput
  IO.println CnLaw.Semantics.AbortionLeaveDays.demoOutput
  IO.println CnLaw.Semantics.WorkInjuryDeathLumpSum.demoOutput
  IO.println CnLaw.Semantics.SocialInsuranceBaseBounds.demoOutput
  IO.println CnLaw.Semantics.TrafficPropertyCompulsory.demoOutput
  CnLaw.Semantics.EcologicalPunitiveDamages.demoOutput
  CnLaw.Semantics.EcologicalTortConcurrent.demoOutput
  CnLaw.Semantics.BankruptcyDischargeRemainder.demoOutput
  CnLaw.Semantics.BankruptcyVoidActs.demoOutput
  CnLaw.Semantics.BankruptcyCrossBorder.demoOutput
  CnLaw.Semantics.ComprehensiveIncomeReconciliation.demoOutput
  CnLaw.Semantics.IndividualIncomeTaxExempt.demoOutput
  CnLaw.Semantics.DivorceEconomicCompensation.demoOutput
  CnLaw.Semantics.DivorcePropertyDivision.demoOutput
  CnLaw.Semantics.CustodySupportModification.demoOutput
  CnLaw.Semantics.VisitationRightEnforcement.demoOutput
  CnLaw.Semantics.AdoptionAgeGap.demoOutput
  CnLaw.Semantics.BequestSupportAgreement.demoOutput
  CnLaw.Semantics.CompanyDissolutionSuit.demoOutput
  CnLaw.Semantics.EmployeeRepresentativeDirector.demoOutput
  CnLaw.Semantics.LiquidationCommitteeDuties.demoOutput
  CnLaw.Semantics.WorkInjuryDisabilityAllowanceRates.demoOutput
  showAdditionalCases
  CnLaw.Semantics.MedicalDamageCompensation.demoOutput
  CnLaw.Semantics.FoodSafetyTenfold.demoOutput
  CnLaw.Semantics.ContractorPaymentRetention.demoOutput
  CnLaw.Semantics.BillLimitationPeriods.demoOutput
  CnLaw.Semantics.DepositInsuranceCap.demoOutput
  CnLaw.Semantics.UrbanMaintenanceTaxRates.demoOutput
  CnLaw.Semantics.UrbanLandUseTaxBrackets.demoOutput
  IO.println CnLaw.Semantics.PropertyTaxRates.demoOutput
  IO.println CnLaw.Semantics.LandAppreciationSuperRate.demoOutput
  IO.println CnLaw.Semantics.StampTaxSchedules.demoOutput
  CnLaw.Semantics.RdSuperDeduction.demoOutput
  IO.println CnLaw.Semantics.DeedTaxRateBand.demoOutput
  CnLaw.Semantics.VehicleVesselTax.demoOutput
  CnLaw.Semantics.CivilAppealPeriods.demoOutput
  CnLaw.Semantics.CivilRetrialWindow.demoOutput
  CnLaw.Semantics.ArbitrationAwardSetAside.demoOutput
  CnLaw.Semantics.ServiceOfProcessPeriods.demoOutput
  CnLaw.Semantics.EvidenceExchangeDeadline.demoOutput
  CnLaw.Semantics.MediationConfirmationProcedure.demoOutput
  CnLaw.Semantics.ExportControlFineJump.demoOutput
  CnLaw.Semantics.AdministrativePenaltyLateSurcharge.demoOutput
  CnLaw.Semantics.AnnualSettlementThreshold.demoOutput
  CnLaw.Semantics.AntimonopolyFines.demoOutput
  CnLaw.Semantics.CompanyLaw.AcceleratedCapital.demoOutput
  CnLaw.Semantics.CompanyLaw.AcceleratedCapitalTiming.demoOutput
  CnLaw.Semantics.ConstructionActualBuilderClaim.demoOutput
  CnLaw.Semantics.IpPunitiveDamages.demoOutput
  CnLaw.Semantics.UltraViresCorporateSurety.demoOutput
  IO.println s!"破产抵销：第 90 日受理，管理人第 100 日收到通知，法院第 150 日驳回抵销无效请求，结果为 {repr (CnLaw.Semantics.InsolvencySetoff.effectiveness ⟨some 90, some 100, .unknown⟩ (some 190) .unreviewed (some (.dismissed 150)))}。"
  IO.println "======================================================================"
