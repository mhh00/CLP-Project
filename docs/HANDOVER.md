# Repository handover checklist

This checklist is for preparing a referenceable handover snapshot of the Secure AI-Assisted IT Helpdesk Management System.

## 1. Suggested GitHub repository About description

Suggested description:

~~~text
Secure AI-Assisted IT Helpdesk Management System — a Flask and Docker Compose helpdesk prototype with role-based access, AI-assisted ticket severity, and security-hardened Nginx/Redis deployment.
~~~

Suggested repository topics:

~~~text
cybersecurity
it-helpdesk
helpdesk
flask
python
docker-compose
nginx
redis
sqlite
scikit-learn
machine-learning
~~~

To apply them in GitHub:

1. Open the repository page: https://github.com/mhh00/CLP-Project
2. In the **About** panel, select the gear/settings icon.
3. Enter the description above.
4. Add the topics above, then save the changes.

Topics describe the technologies and purpose of the repository. Do not describe the prototype as a production service or claim that the AI is fully autonomous.

## 2. Pre-handover validation

Before creating a handover tag:

- [ ] Confirm the intended deployment branch is main.
- [ ] Confirm the working tree is clean and all intended changes are committed.
- [ ] Read the [README](../README.md) and confirm all guide links work.
- [ ] Run the backend unit tests in [TESTING.md](TESTING.md).
- [ ] Run the AI release-gate evaluation in [AI-MODEL-LIFECYCLE.md](AI-MODEL-LIFECYCLE.md).
- [ ] Build and start the Compose stack on the intended Ubuntu/Linux target.
- [ ] Run the application security smoke test and local-only Nginx regression tests.
- [ ] Complete an Employee, IT Support and Administrator workflow check.
- [ ] Test backup and restoration using [BACKUP-RESTORE.md](BACKUP-RESTORE.md).
- [ ] Validate client-IP attribution on the target Linux deployment before relying on per-IP lockout and audit data.
- [ ] Review the GitHub Actions Security Scanning reports and record any outstanding findings.
- [ ] Record the base image, image size, Python/scikit-learn versions, test results and accepted limitations.

The current GitHub Actions workflow is manually triggered; it does not run automatically on pushes or pull requests. See [SECURITY-SCANNING.md](SECURITY-SCANNING.md).

A handover tag records a source-code/documentation snapshot. It does not itself mean that deployment testing, security review or organisational approval has passed. Do not mark tests as passed unless they were actually completed.

## 3. Existing desktop release versus source handover

The repository already has a tag and GitHub Release named desktop-v1.0.0. It contains the Windows desktop installer and points to the desktop-app build commit. It is not a handover snapshot of the current web application, Docker Compose deployment guides or the documentation changes on main. Keep that existing tag and release unchanged. Create a separate v1.0-handover tag for the source repository only after the validation checklist below has been completed.

## 4. Create and push an annotated handover tag

After the pre-handover checks are complete, run these commands from a local clone:

~~~bash
git switch main
git pull --ff-only origin main
git status --short
~~~

Make sure git status is empty. Then create and push the annotated tag:

~~~bash
git tag -a v1.0-handover -m "Secure AI-Assisted IT Helpdesk handover snapshot"
git push origin v1.0-handover
~~~

If a tag with that name already exists, do not move or overwrite it without first checking what it points to. Choose a new tag such as v1.0-handover-2 for a later snapshot.

Verify the tag points to the intended commit:

~~~bash
git show --no-patch --decorate v1.0-handover
git ls-remote --tags origin v1.0-handover
~~~

## 5. Create a GitHub Release

After pushing the tag:

1. Open the repository's **Releases** page.
2. Select **Draft a new release**.
3. Choose the v1.0-handover tag.
4. Use a title such as **v1.0-handover — Deployment and documentation snapshot**.
5. Summarise the included user guide, architecture, AI lifecycle, configuration, testing, deployment and backup documentation.
6. List the known limitations: HTTP-only deployment, Windows Docker Desktop client-IP attribution, English-focused AI recommendations, and the exact tests that were not run or remain outstanding.
7. Publish the release only after checking that the tag and notes describe the same snapshot.

Do not attach live database files, generated ticket exports, environment files, secret keys, user attachments or other confidential deployment data to the release.

## 6. Current known handover limitations

- The default deployment is HTTP-only and intended for a controlled LAN trial.
- Windows Docker Desktop may expose a Docker gateway or proxy address instead of the original client IP. Validate final IP attribution on native Linux.
- The AI model is advisory, English-focused and requires human review for unclear, short, safety-related or security-related tickets.
- Staff feedback is stored and can be exported/evaluated, but the current Docker build does not include the ignored generated feedback export in its image.
- GitHub Actions Security Scanning is manual-only, not push/PR CI.
- A successful scan is not proof that the application is vulnerability-free.

Update this list when the deployment baseline changes or a limitation is resolved.
