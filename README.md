# CloudPocket
A single-user cloud workspace for notes, links and files, with search and category filtering.

## Architecture
```mermaid
flowchart LR
  B[Browser] --> CF[CloudFront]
  CF -->|static app| S[(S3 site, private)]
  CF -->|/api/*| G[API Gateway] --> L[Lambda: FastAPI] --> D[(DynamoDB)]
  L -->|signs URLs| F[(S3 files, private)]
  B <-->|presigned upload and download| F
```
Layout: `backend/` API and storage, `frontend/` React app, `infra/template.yaml` AWS resources and IAM, `tests/`.

**Data model:** one table, partition key `userId` (always `owner`), sort key `id`. Attributes: `type` (note, link, file), `title`, `category`, `content`, `url`, `size`, `status` (files: pending or ready), `createdAt`, `updatedAt`. File bytes are in S3 at `uploads/<id>`.

**API** (all need the `x-api-key` header): `GET/POST /api/items`, `PUT/DELETE /api/items/{id}`, `POST /api/files`, `POST /api/files/{id}/complete`, `GET /api/files/{id}/download`. Local docs: http://127.0.0.1:8000/docs

## Run locally (Ubuntu 24.04)
No AWS account needed. Data and sample items are stored in `.data/`.
```bash
sudo apt update && sudo apt install -y python3-venv python3-pip curl unzip
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend && uvicorn app:app --reload --port 8000
```
Second terminal:
```bash
cd frontend && npm install && npm run dev
```
Open http://localhost:5173 and enter `dev-token`.

Settings have working defaults. To change them, copy `backend/.env.example` to `backend/.env`, edit it and start with `uvicorn app:app --env-file .env`.

## Test
```bash
pytest -q tests
cd frontend && npm run build
```
Then in the browser: add, edit and delete a note; save a link; upload, download and delete a file; search and filter; narrow the window to check the mobile layout.

## Deploy to AWS
1. Install the tools:
```bash
cd /tmp
curl -sSL https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip -o aws.zip && unzip -q aws.zip && sudo ./aws/install
curl -sSLO https://github.com/aws/aws-sam-cli/releases/latest/download/aws-sam-cli-linux-x86_64.zip
unzip -q aws-sam-cli-linux-x86_64.zip -d sam && sudo ./sam/install
cd -
```
2. Sign in with `aws configure sso` (or `aws configure`). Never put keys in the project. The deploying identity needs rights for CloudFormation, IAM, Lambda, API Gateway, DynamoDB, S3 and CloudFront.
3. From the project root, build and deploy. Save the token in a password manager.
```bash
export AWS_REGION=ap-south-1
TOKEN=$(openssl rand -hex 24); echo "$TOKEN"
sam build -t infra/template.yaml
sam deploy --stack-name cloudpocket --region $AWS_REGION --resolve-s3 \
  --capabilities CAPABILITY_IAM --parameter-overrides ApiToken=$TOKEN
```
4. Publish the frontend:
```bash
out() { aws cloudformation describe-stacks --stack-name cloudpocket --region $AWS_REGION \
  --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
(cd frontend && npm ci && npm run build)
aws s3 sync frontend/dist "s3://$(out SiteBucket)" --delete
aws cloudfront create-invalidation --distribution-id "$(out DistributionId)" --paths '/*'
out Url
```
5. Open the URL and enter your token. The AWS workspace starts empty (sample data is local only).

## Cleanup (stops charges; deletes all your data)
Run in the same shell as step 4 (define `out` again if needed).
```bash
aws s3 rm "s3://$(out SiteBucket)" --recursive
aws s3 rm "s3://$(out FilesBucket)" --recursive
sam delete --stack-name cloudpocket --region $AWS_REGION
```
Check afterwards for leftover Lambda log groups in CloudWatch, and the `aws-sam-cli-managed-default` stack and its bucket (delete only if no other SAM project uses them).

## Troubleshooting
| Problem | Fix |
|---|---|
| "Invalid access token" | Local: `dev-token`. AWS: redeploy with a new `ApiToken`. |
| "Request failed (500)" locally | Check the backend is running on port 8000. |
| Vite fails to start | Use Node 22 (`node -v`). |
| `sam build` cannot find Python | It needs `python3.12` (default on Ubuntu 24.04). |
| Upload fails on AWS | Files must be 1 byte to 10 MB. A new bucket can take a while to accept uploads; retry later. |
| API or page errors on AWS | `sam logs --stack-name cloudpocket --region $AWS_REGION --tail`; repeat step 4 for a blank page. |

## Security checklist
- [x] Every API route needs a token; the AWS token must be 24+ characters.
- [x] Input validated; links limited to http and https; uploads capped at 10 MB.
- [x] Buckets block public access; file URLs expire after 5 minutes.
- [x] Lambda can only use its own table and `uploads/*`; API is throttled.
- [ ] Rotate the token if exposed. It is kept in browser localStorage and as a Lambda environment variable.
- [ ] Set an AWS Budgets alert.
- [ ] For more than one user, replace the shared token with Amazon Cognito.
- [ ] Optionally restrict the files bucket CORS origin to your CloudFront URL.

Unfinished uploads are removed by the app when it can; a closed tab may leave a hidden pending record.
