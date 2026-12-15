# Privacy notes for a live deployment

> General guidance only – to be reviewed by the hospital's legal advisor before any live use.
> The demo itself must only ever contain fictional data.

## Lawful basis and consent
- Under India's **Digital Personal Data Protection Act, 2023 (DPDP Act)** the hospital is the *Data Fiduciary*; the suite vendor acts as a *Data Processor* under a written contract.
- Take clear, specific consent for each purpose: appointment communication, reminders on WhatsApp/SMS, marketing (health packages, camps). Marketing consent must be separate and easy to withdraw.
- Give a plain-language notice listing what is collected, why, and how to withdraw consent or complain.
- WhatsApp messages need opt-in and approved templates; offer "STOP" to opt out.

## Data minimisation
- The suite keeps only what it needs (name, mobile, age/gender, appointment details). Clinical records stay in the HIS/EMR.
- The AI assistant should not ask for symptoms or medical history; chat logs are kept for a short, defined period.

## Access control
- Role-based access (as in `core/permissions.py`), individual staff accounts, strong passwords or SSO, MFA for admin roles.
- Least privilege: e.g. marketing sees enquiries, not admissions; front desk cannot see MIS or NABH.
- Audit log of every create/update/delete (present in the demo) plus login history, reviewed regularly.

## Security
- Encryption **in transit** (HTTPS/TLS everywhere, HSTS) and **at rest** (encrypted database storage and backups).
- Hosting location as required by hospital policy; patch management; secrets only in environment variables or a vault.
- Separate production and test environments; never copy real data into demo or test systems.
- AI: send only retrieved hospital information (not patient records) to the model provider, under a data processing agreement.

## Retention and deletion
- Define retention per data type (e.g. unconverted enquiries, chat logs, audit logs) and delete or anonymise after that period.
- Honour data principal rights: access, correction, erasure (subject to medical-record retention rules), and grievance redressal with a named contact.

## Breach handling
- Keep an incident response plan; notify the Data Protection Board of India and affected people as the DPDP Act and its rules require.
- Keep the vendor and sub-processor list up to date.
