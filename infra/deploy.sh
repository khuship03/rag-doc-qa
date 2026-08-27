#!/usr/bin/env bash
# One-shot deploy: builds+deploys the Lambda backend via SAM, then builds the
# frontend pointed at the deployed API and syncs it to the S3 bucket SAM created.
#
# Requires: AWS CLI configured with credentials, SAM CLI, Docker, Node.js.
# Usage: ./deploy.sh <openai-api-key> <pinecone-api-key>

set -euo pipefail

OPENAI_API_KEY="${1:?Usage: ./deploy.sh <openai-api-key> <pinecone-api-key>}"
PINECONE_API_KEY="${2:?Usage: ./deploy.sh <openai-api-key> <pinecone-api-key>}"
STACK_NAME="rag-doc-qa"

cd "$(dirname "$0")"

echo "==> Building SAM application (this builds the Lambda container image)"
sam build --template-file template.yaml

echo "==> Deploying stack '$STACK_NAME'"
sam deploy \
  --stack-name "$STACK_NAME" \
  --resolve-image-repos \
  --capabilities CAPABILITY_IAM \
  --parameter-overrides "OpenAIApiKey=${OPENAI_API_KEY} PineconeApiKey=${PINECONE_API_KEY}" \
  --no-confirm-changeset

API_URL=$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" --output text)
BUCKET_NAME=$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='FrontendUrl'].OutputValue" --output text | sed -E 's#https?://([^.]+)\..*#\1#')

echo "==> API deployed at: $API_URL"

echo "==> Building frontend against the deployed API"
pushd ../frontend >/dev/null
VITE_API_BASE="$API_URL" npm install && VITE_API_BASE="$API_URL" npm run build
popd >/dev/null

echo "==> Syncing frontend to S3 bucket: $BUCKET_NAME"
aws s3 sync ../frontend/dist "s3://${BUCKET_NAME}" --delete

echo "==> Done. Frontend: http://${BUCKET_NAME}.s3-website-$(aws configure get region).amazonaws.com"
echo "==> Don't forget to run backend/app/ingest.py (with the same Pinecone/OpenAI keys) to populate the index."
