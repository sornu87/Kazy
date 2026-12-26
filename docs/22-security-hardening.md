# Security Hardening — incident, PR #11

Incident closed as false positive. See [incident record](incidents/defender-wacatac.md). This branch is not production-approved: Trojan: Script/Wacatac.H!ml, ZIP removed by Defender. Exact infected resource and archive hash unknown. No false-positive determination. Do not restore the archive, weaken endpoint controls, merge, deploy or enable local automation. This branch is not production-approved.

| Finding | Control introduced | Remaining validation |
| --- | --- | --- |
| SEC-01 | Retired scheduling and removed registration; default status | Signed operator tooling and Authenticode trust policy, independent incident clearance |
| SEC-02 | Removed bypass guidance | Windows policy and signature validation by authorised owner |
| SEC-03/05 | Explicit full SHA, digest-pinned pointer and API/web GitHub artifact attestations; expected workflow/ref/commit/hosted runner; promote only after private provenance verification | Attestation availability on private repo plan, preview pull checks |
| SEC-04 | Hosted runner guard and run marker, preflight empty project, isolated network, no import-time mutations | Actual Docker rehearsal |
| SEC-06 | All external action references and official base images pinned. Python hash lock of 12 wheels is committed, mandatory in Docker and Python CI, and checked against direct constraints | Independent wheel provenance review, dependency update process |
| SEC-07 | age authenticated encryption streaming without plaintext host dump; validate archive and integrity before restoring; restricted POSIX permissions; original DB retained | Windows ACL, key backup/recovery, authenticated backup storage and off-site retention must be approved by owner |
| SEC-08 | Reject daemon override variables, validate and bind exact local endpoint before Docker operations | Windows Desktop named-pipe validation in independently authorised test |

CI installs age and creates disposable synthetic encryption identities only on hosted runners; they are never published. No user credentials are read or generated. Existing .env and volumes must stay untouched. ClamAV scans tracked source; Trivy gate scans exact candidate image digests for vulnerabilities/secrets; BuildKit generates SBOM and provenance. These do not certify absence of malware. Existing tags/preview may precede these controls and are unapproved. GitHub private artifact attestations require eligible GitHub plan; failure must block pointer promotion. Never make packages public to work around this.

Base pins sourced from official docker-library/repo-info tag manifests. External actions resolved from their upstream commit endpoints. Review transitive tooling, hash-lock, signing and scanning outputs independently. The Linux x86_64 / CPython 3.12 wheel lock now replaces floating installation in Docker and backend CI. Other platforms require a separate reviewed lock; hashes ensure integrity of the selected wheel bytes, not publisher trust. Do not approve or run manual commands until security gate, independent incident and backup review are complete. No automatic local deployment.
