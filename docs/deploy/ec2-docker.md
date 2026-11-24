<!--
Adapted for the Python chat service from the Pulse client deploy procedure
(.sources/project-sources/production/ec2-docker/deploy.md). IDs are placeholders.
Differences from the source: no NEXT_PUBLIC build-args (config is read at container start from
Secrets Manager / env), container port 8080, health path /health.
-->

# AWS EC2 Blue-Green Deploy (Docker/ECR, via GitHub Actions + SSM)

## Live infrastructure (fill in per project)

| Resource | Value |
|---|---|
| AWS account | `110015905368` |
| EC2 instance | `<instance-id>` |
| ECR repo | `pulse-chat-app`, image scanning + encryption on |
| IAM role (CI) | Assumable only via OIDC from `repo:<org>/<repo>:ref:refs/heads/main`, scoped to this ECR repo + `ssm:SendCommand` on this one instance - no static AWS keys in CI |
| Domain | Fronted by a CDN/proxy if one exists - this instance's IP is not the direct domain target |

## Deploy trigger and concurrency

Triggered by a `workflow_run` on CI success for `main`, plus manual `workflow_dispatch`.

**Critical concurrency rule:** the EC2 side mutates fixed-name containers (`pulse-chat`,
`pulse-chat-prev`) for the blue-green swap. Two overlapping deploys racing on the same host will
corrupt the swap. Set `concurrency: { group: deploy-production, cancel-in-progress: false }` -
**never** cancel an in-flight run. A cancelled GitHub job does not stop an already-dispatched SSM
command on the box, so cancelling here just lets a second swap start while the first is still
mutating containers.

## Pipeline steps

1. Checkout the exact commit that triggered the deploy (`workflow_run.head_sha`, or `github.sha`
   on manual dispatch - not `main`'s current tip, it may have moved).
2. Assume the CI deploy role via OIDC (`aws-actions/configure-aws-credentials`).
3. Log in to ECR (`aws-actions/amazon-ecr-login`).
4. Build and push the runtime image (`target: runner`), tagged by commit SHA **and** `latest`.
5. Trigger `scripts/deploy/ec2-redeploy.sh` on the EC2 box via **SSM `send-command`**
   (`AWS-RunShellScript`) - not SSH. Pass the script inline via a heredoc so nothing is
   pre-staged on the box, plus the image tag.
6. Poll `ssm get-command-invocation` (bounded loop, 60 x 10s); fail the job with stdout/stderr
   surfaced if the command fails, is cancelled, or times out.
7. Verify live: curl the public `/health` endpoint and one real endpoint that touches the DB and
   broker through the public domain, so the check exercises the new container.

## Skeleton (`.github/workflows/deploy.yml`)

```yaml
name: Deploy

on:
  workflow_run:
    workflows: [CI]
    types: [completed]
    branches: [main]
  workflow_dispatch: {}

concurrency:
  group: deploy-production
  cancel-in-progress: false

permissions:
  id-token: write
  contents: read

jobs:
  deploy:
    runs-on: ubuntu-latest
    if: ${{ github.event_name == 'workflow_dispatch' || github.event.workflow_run.conclusion == 'success' }}
    env:
      DEPLOY_SHA: ${{ github.event_name == 'workflow_dispatch' && github.sha || github.event.workflow_run.head_sha }}
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ env.DEPLOY_SHA }}

      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::110015905368:role/pulse-chat-gh-deploy-role
          aws-region: eu-central-1

      - uses: aws-actions/amazon-ecr-login@v2

      - uses: docker/build-push-action@v6
        with:
          context: .
          target: runner
          push: true
          tags: |
            110015905368.dkr.ecr.eu-central-1.amazonaws.com/pulse-chat-app:${{ env.DEPLOY_SHA }}
            110015905368.dkr.ecr.eu-central-1.amazonaws.com/pulse-chat-app:latest

      - name: Trigger redeploy on EC2 via SSM
        id: deploy
        run: |
          SHA="${{ env.DEPLOY_SHA }}"
          jq -n --rawfile script scripts/deploy/ec2-redeploy.sh --arg sha "$SHA" \
            '{commands: [("cat <<'"'"'DEPLOY_SCRIPT_EOF'"'"' > /tmp/redeploy.sh\n" + $script + "\nDEPLOY_SCRIPT_EOF"), ("bash /tmp/redeploy.sh " + $sha)]}' \
            > /tmp/ssm-params.json
          CMD_ID=$(aws ssm send-command \
            --instance-ids <instance-id> \
            --document-name AWS-RunShellScript \
            --parameters file:///tmp/ssm-params.json \
            --region eu-central-1 \
            --query "Command.CommandId" --output text)
          echo "command_id=$CMD_ID" >> "$GITHUB_OUTPUT"

      - name: Wait for redeploy to finish
        run: |
          for i in $(seq 1 60); do
            STATUS=$(aws ssm get-command-invocation \
              --command-id "${{ steps.deploy.outputs.command_id }}" \
              --instance-id <instance-id> \
              --region eu-central-1 \
              --query "Status" --output text 2>/dev/null || echo "Pending")
            echo "status: $STATUS"
            if [ "$STATUS" = "Success" ]; then exit 0; fi
            if [ "$STATUS" = "Failed" ] || [ "$STATUS" = "Cancelled" ] || [ "$STATUS" = "TimedOut" ]; then
              aws ssm get-command-invocation --command-id "${{ steps.deploy.outputs.command_id }}" --instance-id <instance-id> --region eu-central-1 --query "StandardOutputContent" --output text
              aws ssm get-command-invocation --command-id "${{ steps.deploy.outputs.command_id }}" --instance-id <instance-id> --region eu-central-1 --query "StandardErrorContent" --output text
              exit 1
            fi
            sleep 10
          done
          echo "Timed out waiting for deploy command."
          exit 1

      - name: Verify live
        run: |
          curl -sf https://pulserehab.app/health
```

## Notes

- Build-and-push only gets the image into ECR; the redeploy script does the container swap.
- The redeploy script gates the swap on a health check. The `/health` endpoint must check the DB
  (and the broker if the service depends on it), not only return 200.
