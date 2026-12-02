# Container image decision and fallback

## 1. Current decision: retain Alpine on main

The main-branch Dockerfile uses:

~~~dockerfile
FROM python:3.12-alpine3.24
~~~

**Decision:** Retain the Alpine-based image as the current main-branch image. It was adopted in merged [PR #13](https://github.com/mhh00/CLP-Project/pull/13), which addressed Trivy findings in the previous Debian-based image and added the COOP, COEP and CORP response headers identified during the security review.

The PR recorded the following evidence from its validation run:

- Trivy reported zero High and zero Critical findings in the Alpine image, compared with 44 High findings across eight CVEs in the previous Debian image.
- The ZAP baseline reported zero High, Medium and Low alerts after the response-header changes.
- The security workflow, application/CSRF checks, importer tests, Nginx hardening tests and runtime-validation job passed in that recorded run.
- The Alpine image was approximately 51 MiB larger than the previous image (555.6 MB compared with 502.2 MB). This increase was accepted.
- Alpine uses musl rather than glibc. The scientific Python dependencies were built from source in the PR validation and passed the tests run at that time.

These are **historical results from PR #13**, not a guarantee that the current image has no vulnerabilities. Re-run the security workflow and validate the image when dependencies, the base-image version or Dockerfile changes.

The Dockerfile comment that calls Alpine an "experimental candidate only" is outdated relative to the merged PR and the current main-branch decision. The image remains subject to ongoing security and runtime testing, but Alpine is the selected mainline base image.

## 2. Why the Dockerfile has extra build steps

The image uses scikit-learn, NumPy and SciPy. Alpine uses musl, so the Python scientific stack may need native compilation rather than using the same prebuilt wheels available on glibc-based images.

The Dockerfile therefore:

1. Installs temporary compiler and native build packages.
2. Installs the Python requirements.
3. Removes the temporary build packages.
4. Keeps the native runtime libraries needed by the installed packages.
5. Trains the severity model in the image using the fast training configuration.
6. Creates the non-root runtime account UID/GID 10001 and grants write access only to the intended model and instance directories.

Do not remove the runtime libraries or change the package-install steps without rebuilding the image and checking that the application and AI model still work.

## 3. Fallback: restore the previous Debian slim Dockerfile

The repository's previous main-branch Dockerfile used the official python:3.12-slim image. Its contents are available at the main-branch commit immediately before PR #13:

~~~text
3235dc9cb3e01cfa0806eb579617ea01f3022aa7
~~~

To restore that Dockerfile locally, run this from the repository root:

~~~bash
git show 3235dc9cb3e01cfa0806eb579617ea01f3022aa7:Dockerfile > Dockerfile
~~~

This restores the full previously used Debian Dockerfile, including its apt-independent pip install and Debian group/user creation commands. Do not change only the FROM line in the Alpine Dockerfile: the apk package commands and Alpine-specific addgroup/adduser syntax would fail on Debian.

Review the diff before building:

~~~bash
git diff -- Dockerfile
~~~

Build and validate the fallback image:

~~~bash
docker compose build --no-cache app
docker compose up -d
docker compose ps -a
docker compose logs --tail=200 app nginx
docker compose exec app id
docker compose exec app python -c "from ai.severity_model import predict_severity; print(predict_severity('Printer offline', 'The office printer is not responding.'))"
~~~

The app should still run as UID/GID 10001. Confirm the model prediction succeeds and the app reports healthy. Then run the tests in [TESTING.md](TESTING.md), including the security smoke test and local-only Nginx tests. Re-run the GitHub Actions Security Scanning workflow and review the Trivy image report before treating the fallback as accepted.

The fallback Dockerfile does not roll back application code, database contents, environment settings or Nginx configuration. Do not delete the helpdesk_instance volume. If the database was migrated by a later application version, changing the image base alone does not reverse those migrations.

To restore the Alpine Dockerfile after testing the fallback, use Git to discard only the local Dockerfile change if it has not been committed, or restore the Dockerfile from the current main branch. Do not discard unrelated working-tree changes.

## 4. Release and maintenance checks

When changing the base image or Python dependencies:

- Check the build succeeds from a clean cache.
- Check model training completes during the Docker build.
- Check the model checksum is verified before the model is loaded.
- Check the non-root runtime user and writable instance volume.
- Check Redis and Nginx health.
- Run the application, AI and Nginx regression tests.
- Review Trivy and ZAP reports, and document remaining findings.
- Record image size and the exact base image tag.
- Keep the result and any accepted trade-offs in the security remediation log.

Do not describe either base image as vulnerability-free. A clean scan is evidence from a particular run and tool/advisory database, not a permanent security guarantee.
