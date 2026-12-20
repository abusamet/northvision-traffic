# Security Policy

## Reporting

Report vulnerabilities privately to the maintainer through the repository's
security advisory feature instead of opening a public issue.

## Operator responsibilities

- Keep RTSP credentials, bot tokens, and webhook secrets in environment
  variables; never commit them. `.env.example` lists variable names only.
- Restrict camera network access; treat evidence frames and recordings as
  sensitive personal data with access control and retention limits.
- Case drafts require human officer approval before issuing; do not remove
  or bypass that gate in deployments.
- Review privacy masking zones and local consent/law requirements before
  pointing cameras at people.
