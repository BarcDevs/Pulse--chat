<!--
Adapted for the Python chat service from the Pulse server deploy procedure
(.sources/project-sources/production/ec2-rds/deploy.md). IDs are placeholders.
The Prisma/tsc build gotchas of the source are Node-only and were dropped.
Opinionated infra (SSM over SSH, OIDC over static keys, health-gated blue-green): adopt the shape,
not necessarily every choice.
-->

# AWS EC2 + RDS Deployment (Python chat service)

The service runs on **EC2 + RDS**. The client proxies to it over a private VPC rather than
exposing this instance's IP directly. Redis/RabbitMQ (if the chat service uses them) follow the
same rule: private network only, credentials in Secrets Manager.

## Live infrastructure (fill in per project)

| Resource | Value |
|---|---|
| AWS account | `110015905368` |
| EC2 instance | `<instance-id>` - sizing/AMI/volume per load, encrypted root volume |
| RDS instance | `<rds-endpoint>`, encrypted, deletion-protected, **not publicly accessible** |
| Domain | Proxied through the client/front-door, not pointed at this instance's IP directly |
| EC2 security group | SSH restricted to operator IP only; app port open only to the client/front-door |
| RDS security group | DB port restricted to the EC2 security group only, no public CIDR |
| IAM role (EC2) | Scoped `secretsmanager:GetSecretValue` on exactly the app's secrets, `AmazonSSMManagedInstanceCore` for SSM Run Command, ECR pull scoped to this app's repo only |
| IAM role (CI) | `pulse-chat-gh-deploy-role`, assumable only via OIDC from the `aws-production` environment of this repo (exact subject below) - **no static AWS keys stored in CI** |
| CloudTrail | Multi-region, log file validation on |
| ECR | Image scanning on push, encryption on |

## CI role trust policy (GitHub OIDC)

`.github/workflows/deploy.yml` assumes `pulse-chat-gh-deploy-role` (account `110015905368`, region
`eu-central-1`). The job runs in the `aws-production` environment, so GitHub puts the environment
into the token subject, not the branch. A `ref:refs/heads/main` subject never matches.

This repo uses GitHub's immutable subject format, with the numeric owner and repo ids:
`repo:BarcDevs@94045477/Pulse--chat@1470242207:environment:aws-production`. The plain
`repo:BarcDevs/Pulse--chat:...` form does not match, so a trust policy written from the name alone
fails with `Not authorized to perform sts:AssumeRoleWithWebIdentity`.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::110015905368:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:BarcDevs@94045477/Pulse--chat@1470242207:environment:aws-production"
        }
      }
    }
  ]
}
```

Recreating the role or renaming or transferring the repo changes the ids: read the subject from the
failing run's token (or the repo's OIDC settings) and update the policy.

The `aws-production` environment has a deployment branch policy that allows only `main`, so only a
run on `main` gets the environment and can assume the role. It has no required reviewers: anyone who
can dispatch the workflow on `main` deploys without a second approval.

## Secrets (AWS Secrets Manager)

Store every credential and API key as its own secret - DB credentials, JWT signing secret, broker
credentials, any third-party keys. Non-secret config can be a plain env var passed at container
start.

**The EC2 instance role reads these directly - no keys ever live in `.env` files or shell history
on the box itself.** The app reads them once at startup through the config module.

**Required secrets** (named like the server's `pulse/app/<NAME>`; proposals, create them before the first deploy; `scripts/deploy/ec2-redeploy.sh` aborts the deploy if one is missing):

| Secret | Used for |
|---|---|
| `pulse/app/CHAT_INTERNAL_API_KEY` | shared key with the Node server (same value on both sides) |
| `pulse/app/CHAT_DATABASE_URL` | the chat service's own database URL (`sslmode=verify-full` with the RDS bundle) |
| `pulse/app/OPENAI_API_KEY` | production model key (already exists for the server) |
| `pulse/app/GOOGLE_AI_API_KEY` | the regular Google key, passed to the container as `GOOGLE_API_KEY` for the fallback model (already exists for the server; never the free key) |
| `pulse/app/REDIS_PASSWORD` | Redis container password (already exists for the server) |

**API version:** not stored in AWS. It is set in `scripts/deploy/ec2-redeploy.sh` (`API_VERSION`, overridable
with `CHAT_API_VERSION`), the way the server's script sets `SERVER_API_VERSION`. The Node server must use the
same value as `CHAT_SERVICE_API_VERSION`; the chat's version is its own, not derived from the server's.

## Database connection string

RDS enforces SSL. The connection string must request it explicitly:

```
postgresql://<user>:<pass>@<db-endpoint>:5432/<db>?sslmode=require
```

For the RDS CA bundle, copy `certs/rds-global-bundle.pem` into the image (as the Pulse server does)
and point the driver at it (`sslrootcert=/etc/ssl/rds-global-bundle.pem` with `sslmode=verify-full`).
Omitting SSL can fail with a misleading "access denied" error - the real cause is the server
rejecting a plaintext connection, not permissions. Don't chase permissions first.

## Redeploy - automated (CI/CD)

See `ec2-docker.md` for the workflow. The redeploy script on the box:
- Starts the new image as a candidate on a staging port.
- Gates the swap on a **readiness check that actually queries the DB** - a bare liveness 200 with a
  broken connection string is not sufficient.
- Swaps the candidate into production only after it passes; restores the previous container if
  the swapped-in one fails its own health check.

Migrations are NOT run on container start (it races across replicas). Run them as a one-off step
before the rollout, and refuse destructive statements (`DROP`/`RENAME`) in the automated path:
those ship manually under a maintenance window.

### Manual redeploy (fallback - e.g. CI/CD itself is broken)

1. SSH in with the operator key.
2. Pull the already-pushed image and run `scripts/deploy/ec2-redeploy.sh` with an explicit tag.
3. Verify against a real DB-backed route, not just a liveness endpoint.

## Not yet done (fill in per project)

- Staging subdomain - not yet configured.
