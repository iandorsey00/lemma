# Lemma development

Run sh scripts/check.sh from the repository root. Use a fresh temporary home for manual tests. The cloud environment needs Python 3.12 and Node 22, with no package installation. Keep live model tests off. macOS CI checks Swift code and browser signatures.

Use fictional fixtures. Never import home directories, per-account configurations, branding artwork from user accounts, credentials, machine names, private addresses or production logs. Keep default phone chat stateless. Test signed updates, revocation, account boundaries and deletion before submitting changes. Do not install services, publish releases or change network policies in cloud tasks.
