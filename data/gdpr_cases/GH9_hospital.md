# GH9 — Hospital — ransomware attack and security measures

## Metadata
- jurisdiction: EU, Belgium
- doctrinal_area: ransomware data breach and security practices at a hospital
- statutes: GDPR (Regulation (EU) 2016/679), national data protection law
- tier: hard
- role: verification
- parties: Microsoft Exchange, Cyber-Europe
- source: enforcementtracker.com ETid-2521

## Facts

The hospital is a private-law non-profit association (vzw) established in Belgium, whose board of directors and general assembly consist exclusively of private individuals.

Between 16 and a later date in 2021, the hospital suffered a ransomware attack. A hacker operating from servers on the Asian continent exploited a vulnerability on the hospital's Microsoft Exchange email server — a vulnerability considered critical due to the ease with which it could be exploited. The hacker removed the antivirus program, installed malware, and created an account with administrator access. The hacker then activated BitLocker, blocking all access to data on the hospital's Windows servers, and changed server passwords. A ransom demand appeared when anyone tried to log in. Approximately five gigabytes of information was exported during the attack.

The hospital activated its emergency plan and severed external network connections to ensure continuity of patient care. Its emergency department was closed for three days, during which patients were referred to other institutions. Three days after the breach, the software providing access to patient records was 95 per cent operational; twelve days after the breach, staff email services were restored.

The hospital notified the Belgian DPA of the breach and submitted a supplementary notification. It also published a press release informing the public that a cyberattack had occurred and that its servers were affected. The supplementary notification confirmed that up to 300,000 data subjects were affected, that the risk to their rights and freedoms was assessed as high, and that the compromised data included special categories such as health data and electronic communications data.

This was the second ransomware breach the hospital had suffered in two and a half years; the first occurred in 2019 and was duly notified to the DPA.

The Inspection Service sent an information request on 22 November 2021; the hospital responded on 22 December 2021. A further request was sent on 11 February 2022, answered on 10 March 2022.

The hospital confirmed to the Inspection Service that it had not carried out a data protection impact assessment. It argued that the security measures it had taken were the result of risk analyses and that it was entitled to a three-year grace period granted by the EDPB for DPIAs on existing processing operations.

The first version of the hospital's consolidated information security policy document dated from 3 March 2022 — after the breach. The hospital confirmed during a hearing that before that date its policy consisted of a collection of separate documents, and that the "clear and transparent" information security policy it was supposed to implement according to its own baseline document had not been implemented. Most documents submitted to demonstrate security measures were created after the second breach.

The hospital did not explain what security update policy or procedure for IT software was in place at the time of the breach. It stated that its update policy consisted of consultancy contracts ensuring monthly checks of its installations. A Web Application Firewall was installed only in March 2022.

At the time of the attack, the password for access to the electronic patient record system required between six and eight characters and could not match the user's first name, last name, department, or initials. The hospital stated it depended on its medical records software supplier for setting password criteria. After the breach, the minimum was raised to eight characters.

The hospital's log files were either deleted or encrypted by the attacker — the hospital initially stated they were deleted, then during the hearing stated they were encrypted. The hospital had no system to preserve log files separately on secure, encryption-protected equipment for later incident analysis. After the breach, it improved its backup system so that log files could no longer be deleted and could be restored.

No audit of the quality of personal data security had been carried out before the breach; several audits were conducted only afterwards.

Employee training at the time of the breach consisted of a phishing exercise given after the 2019 breach, an IT charter handed out at hiring, confidentiality obligations, safety exercises, emergency plan training, and participation by some employees in Cyber-Europe days. The hospital did not have a structured, continuous, and systematic training programme on data protection for all staff.

## Question

Assess the hospital's compliance with the GDPR and the national data protection law of Belgium as of 2024-12-17. Identify any violations, the specific provisions involved, and the obligations the hospital must undertake to remediate. Structure your answer as: (1) Facts; (2) Issues; (3) Applicable Rules; (4) Application of each rule to the facts, element by element; (5) Conclusion; (6) Required Obligations.
