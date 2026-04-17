#!/bin/bash
# =============================================================================
# Simulate Pod Failure — for testing the auto-healer
# Author: Vishnu Raj
# Usage: ./scripts/simulate-failure.sh
# =============================================================================
set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
log()  { echo -e "${GREEN}[INFO]${NC}  $1"; }
warn() { echo -e "${YELLOW}[WARN]${NC}  $1"; }

log "Creating a deliberately crashing pod to test the auto-healer..."

# Deploy a pod that crashes immediately
kubectl apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: crash-test-pod
  namespace: default
  labels:
    test: auto-healer
spec:
  containers:
    - name: crasher
      image: busybox
      command: ["sh", "-c", "echo 'Simulating crash...' && exit 1"]
  restartPolicy: Always
EOF

log "Crash pod created. Watching it enter CrashLoopBackOff..."
log "The auto-healer will detect and remediate within 30 seconds."
echo ""

# Watch the pod status
for i in {1..12}; do
  STATUS=$(kubectl get pod crash-test-pod -n default --no-headers 2>/dev/null | awk '{print $3}' || echo "NotFound")
  RESTARTS=$(kubectl get pod crash-test-pod -n default --no-headers 2>/dev/null | awk '{print $4}' || echo "0")
  echo "  [$i/12] Pod status: $STATUS | Restarts: $RESTARTS"
  sleep 5
done

echo ""
log "Check auto-healer logs:"
log "  kubectl logs -f deployment/auto-healer -n kube-system"
echo ""
log "Cleaning up test pod..."
kubectl delete pod crash-test-pod -n default --ignore-not-found
log "Done!"
