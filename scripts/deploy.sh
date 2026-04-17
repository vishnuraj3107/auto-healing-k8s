#!/bin/bash
# =============================================================================
# Auto-Healing K8s — Deploy Script
# Author: Vishnu Raj
# =============================================================================
set -euo pipefail

GREEN='\033[0;32m'; BLUE='\033[0;34m'; NC='\033[0m'
log() { echo -e "${GREEN}[INFO]${NC} $1"; }
section() { echo -e "\n${BLUE}══════════════════════════════════════${NC}\n  $1\n${BLUE}══════════════════════════════════════${NC}\n"; }

section "Deploying Auto-Healing Kubernetes Infrastructure"

# Create secret for Slack webhook
SLACK_URL=${SLACK_WEBHOOK_URL:-""}
kubectl create secret generic auto-healer-secrets \
  --from-literal=slack-webhook-url="$SLACK_URL" \
  -n kube-system --dry-run=client -o yaml | kubectl apply -f -

# Apply all manifests
log "Applying Kubernetes manifests..."
kubectl apply -f k8s/base/deployment.yaml

# Wait for rollout
log "Waiting for auto-healer to start..."
kubectl rollout status deployment/auto-healer -n kube-system --timeout=3m

# Apply Prometheus alert rules
log "Applying alert rules..."
kubectl apply -f monitoring/alerts/healer-alerts.yaml 2>/dev/null || true

section "✅ Auto-Healer Deployed!"
log "Watch logs: kubectl logs -f deployment/auto-healer -n kube-system"
log "Metrics:    kubectl port-forward svc/auto-healer-metrics -n kube-system 8080:8080"
log "Test it:    ./scripts/simulate-failure.sh"
