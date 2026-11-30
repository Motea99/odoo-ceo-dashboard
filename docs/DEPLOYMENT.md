# Deployment guide

## Authenticated addon rollout

This checklist is for a future customer rollout. Run it against the intended Odoo instance and record the results there. The [compatibility matrix](COMPATIBILITY.md) summarizes the environments already exercised.

- [ ] Confirm the intended Odoo revision, Python and PostgreSQL versions, business apps, customizations, and company structure.
- [ ] Verify the approved ZIP. Confirm a coordinated backup and a tested restore path for the database, filestore, and prior addon source.
- [ ] Install or upgrade the standalone addon in staging with the [installation guide](INSTALLATION.md). Use a staging copy protected according to the site's data policy.
- [ ] Compare sample KPIs to their source records for the same company, period, and permissions. Check app-not-installed, empty, and restricted states, and reconcile department attribution.
- [ ] Verify the authorized viewer, ordinary internal user, restricted-company user, and app-restricted user. Review existing users for direct assignments after upgrade.
- [ ] Have the technical owner approve the maintenance window, package, rollback point, and acceptance results before rolling out to the customer environment.

## Anonymous Codespaces showcase

The public link in the [README](../README.md) is the temporary forwarded Nginx endpoint. It serves synthetic fixtures from a separate showcase database. The dedicated demo setup keeps Odoo and PostgreSQL internal and uses the demonstration companion for anonymous, read-only views. **Never install the companion on a real company database.**

See the [demo operator runbook](../demo/README.md) for provisioning, controlled updates, and rollback. Review the [verification report](TEST_REPORT.md) for the current public endpoint checks and older Arena records. The Codespace, port forwarding, database, filestore, and activation window are managed by the operator. The repository's static screenshots remain available independently of Codespaces.
