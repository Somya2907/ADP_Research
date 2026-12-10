# GM10 — Bees S.r.l. — handling of erasure and opposition requests

## Metadata
- jurisdiction: EU, Italy
- doctrinal_area: handling of erasure and opposition requests
- statutes: GDPR (Regulation (EU) 2016/679), national data protection law
- tier: medium
- role: verification
- parties: Bees S.r.l., HubSpot, Sylius
- source: enforcementtracker.com ETid-3397

## Facts

Bees S.r.l. is a company with its registered office in Milano, Piazza Eleonora Duse 2. Founded as a start-up in 2017, the company describes itself as a leader in the ready-to-eat meal box market in Italy.

On 2 December 2025, a data subject sent Bees S.r.l. a request to oppose the processing of personal data and to erase that data. The opposition request specifically concerned the sending of advertising material, direct sales, market research, and commercial communications. The following day, the data subject received confirmation that the request had been accepted. After receiving that confirmation, the data subject received 33 further commercial emails from Bees S.r.l. No evidence emerged of prior consent by the data subject to receive commercial communications or of any existing contractual relationship with the company.

The data subject filed a complaint on 13 December 2025, which was received by the authority on 16 December 2025.

Bees S.r.l. replied on 6 February 2026, stating that it had deleted the complainant's data from its own backend database but not from its CRM (Customer Relationship Management) system. The company attributed this to a human error caused by the simultaneous receipt of another email from the same data subject asking about a shipment. On 22 April 2026 and again on 30 April 2026, Bees S.r.l. confirmed that it had subsequently deleted the complainant's data from the CRM as well.

The complainant submitted counter-arguments on 24 April 2026, reaffirming the complaint and contesting the company's account of events.

At the time of the incident, Bees S.r.l. used an entirely manual procedure for handling opposition and erasure requests. This procedure required an operator to manually intervene on two separate systems: the HubSpot CRM and the Sylius backend database. Specifically, the operator had to access HubSpot and delete the user profile from the CRM, then separately access the Sylius backend and delete the user from that database.

In its defence memorandum submitted on 16 July 2026, Bees S.r.l. stated it had undertaken structural corrective action, re-engineering the entire erasure request management process. The company transitioned from the manual procedure to an automated process: deleting a user from the Sylius backend now triggers automatic synchronisation with HubSpot CRM and sends an automatic confirmation email to the data subject. Bees S.r.l. also implemented an emergency procedure for manual data deletion in case of backend system malfunction, initiated internal training for employees, and introduced specific privacy policies for handling data protection requests.

## Question

Assess Bees S.r.l.'s compliance with the GDPR and the national data protection law of Italy as of 2026-09-03. Identify any violations, the specific provisions involved, and the obligations Bees S.r.l. must undertake to remediate. Structure your answer as: (1) Facts; (2) Issues; (3) Applicable Rules; (4) Application of each rule to the facts, element by element; (5) Conclusion; (6) Required Obligations.
