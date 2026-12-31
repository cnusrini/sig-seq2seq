# Security Policy

## Supported Versions

| Version | Supported |
| ------- | --------- |
| Latest 0.1.x release | Yes |
| Earlier releases | No |

This is a research release. It is not intended for patient care decisions.

## Reporting a Vulnerability

Please do not open a public issue for a vulnerability.

Report vulnerabilities privately through GitHub private vulnerability reporting: go to the repository's **Security** tab and choose **Report a vulnerability**. This is the only supported reporting route.

Reports are reviewed as maintainer time allows.

Use made-up examples only in your report, including in private reports. Do not include real prescription text, patient identifiers, secrets, or model artifacts.

## Handling Prescription Text Safely

- Never paste real prescriptions or patient-identifying information into issues, pull requests, or vulnerability reports — use invented examples.
- Do not commit secrets, credentials, or model artifacts to the repository.
- Processing runs locally; that is a technical property of the code, not a guarantee of privacy or regulatory compliance.

## Reporting Parsing Mistakes

A misread abbreviation or other parsing mistake is not a vulnerability. Please report those in a normal public issue, using a made-up example that shows the problem.
