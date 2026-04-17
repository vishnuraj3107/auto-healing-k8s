# 🔧 Auto-Healing Kubernetes Infrastructure

A production-grade **Self-Healing Kubernetes SRE System** that automatically detects failures, remediates issues, triggers autoscaling, sends real-time Slack alerts, and logs every incident — eliminating manual intervention and 3am wake-up calls.

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)
![Kubernetes](https://img.shields.io/badge/Kubernetes-1.28-blue?logo=kubernetes)
![Prometheus](https://img.shields.io/badge/Prometheus-Monitoring-orange?logo=prometheus)
![Grafana](https://img.shields.io/badge/Grafana-Dashboards-orange?logo=grafana)
![Slack](https://img.shields.io/badge/Slack-Alerts-4A154B?logo=slack)
![Terraform](https://img.shields.io/badge/Terraform-IaC-purple?logo=terraform)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 📋 Table of Contents
- [Problem Statement](#problem-statement)
- [Architecture Overview](#architecture-overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Quick Start](#quick-start)
- [How Auto-Healing Works](#how-auto-healing-works)
- [Alerting & Incident Management](#alerting--incident-management)
- [Project Structure](#project-structure)
- [Author](#author)

---

## 🚨 Problem Statement

In production Kubernetes environments, the following failures happen daily:
- Pods crash and restart repeatedly (CrashLoopBackOff)
- Nodes become overloaded (CPU/Memory > 80%)
- Deployments get stuck mid-rollout
- Engineers get paged at 3am for issues that could be fixed automatically

**This project solves all of the above — automatically, without human intervention.**

---

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    Kubernetes Cluster                            │
│                                                                  │
│   ┌─────────────┐    ┌──────────────────────────────────────┐   │
│   │  Prometheus  │───▶│        Auto-Healer Service           │   │
│   │  (Metrics)   │    │                                      │   │
│   └─────────────┘    │  ┌─────────────┐ ┌────────────────┐  │   │
│                       │  │ Pod Watcher │ │ Node Watcher   │  │   │
│   ┌─────────────┐    │  └──────┬──────┘ └───────┬────────┘  │   │
│   │   Grafana   │    │         │                 │           │   │
│   │ (Dashboard) │    │  ┌──────▼─────────────────▼────────┐ │   │
│   └─────────────┘    │  │        Remediation Engine        │ │   │
│                       │  │  restart │ scale │ cordon │ log  │ │   │
│                       │  └──────────────────┬─────────────┘ │   │
│                       └─────────────────────│───────────────┘   │
└─────────────────────────────────────────────│───────────────────┘
                                              │
                    ┌─────────────────────────▼──────────────────┐
                    │           Notification Layer                 │
                    │   Slack Alert │ Incident Log │ GitHub Issue │
                    └────────────────────────────────────────────┘
```

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **Pod Auto-Restart** | Detects CrashLoopBackOff pods, restarts them, logs incident |
| **Node Autoscaling** | Triggers scale-up when node CPU > 80% for 5 minutes |
| **Node Cordoning** | Automatically cordons unhealthy nodes to prevent new pod scheduling |
| **Slack Alerts** | Real-time notifications with pod name, namespace, error, and action taken |
| **Incident Logging** | Every remediation logged to file + Prometheus metric |
| **Grafana Dashboard** | Live incident timeline, heal success rate, cluster health score |
| **Self-Healing Loop** | Runs every 30 seconds, continuously watching the cluster |
| **Dry-Run Mode** | Test the healer without actually making changes |

---

## 🛠️ Tech Stack

| Tool | Purpose |
|------|---------|
| **Python 3.11** | Core auto-healing engine |
| **kubernetes (python client)** | Watch and remediate cluster resources |
| **Prometheus Client** | Expose custom healing metrics |
| **Grafana** | Incident timeline dashboard |
| **Slack Webhooks** | Real-time alerting |
| **Terraform** | Provision supporting AWS infrastructure |
| **Docker** | Containerize the healer |
| **Kubernetes** | Deployment target |

---

## 🚀 Quick Start

### Prerequisites
```bash
kubectl version --client
python3 --version   # 3.11+
docker --version
```

### 1. Clone the repository
```bash
git clone https://github.com/vishnuraj3107/auto-healing-k8s.git
cd auto-healing-k8s
```

### 2. Configure environment
```bash
cp .env.example .env
# Edit .env with your Slack webhook URL
```

### 3. Deploy to Kubernetes
```bash
chmod +x scripts/deploy.sh
./scripts/deploy.sh
```

### 4. Simulate a failure to test healing
```bash
chmod +x scripts/simulate-failure.sh
./scripts/simulate-failure.sh
```

### 5. Watch the healer in action
```bash
kubectl logs -f deployment/auto-healer -n kube-system
```

---

## 🔄 How Auto-Healing Works

### Pod Healing Flow
```
Pod enters CrashLoopBackOff
         ↓
Healer detects (restart_count > 3)
         ↓
Checks if pod has been restarted in last 5 min
         ↓
If NO  → Deletes pod (Kubernetes recreates it fresh)
If YES → Scales deployment up by 1 replica as buffer
         ↓
Sends Slack alert with full context
         ↓
Logs incident with timestamp, pod, namespace, action
         ↓
Increments Prometheus counter (healer_actions_total)
```

### Node Healing Flow
```
Node CPU > 80% for 5 minutes
         ↓
Healer detects via Prometheus metrics API
         ↓
Triggers Cluster Autoscaler annotation
         ↓
Cordons node if CPU > 95% (stops new pod scheduling)
         ↓
Sends Slack alert: "Node overloaded, autoscaling triggered"
         ↓
Logs to incident timeline
```

---

## 📊 Alerting & Incident Management

### Slack Alert Format
```
🚨 [AUTO-HEALER] Pod Failure Detected
━━━━━━━━━━━━━━━━━━━━━━━━━━━
Namespace : production
Pod       : web-app-xyz-abc
Restarts  : 7
Action    : Pod deleted and rescheduled
Time      : 2025-04-15 14:32:01 UTC
Status    : ✅ Remediation successful
━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### Prometheus Metrics Exposed
| Metric | Description |
|--------|-------------|
| `healer_actions_total` | Total healing actions taken |
| `healer_pods_restarted` | Pods automatically restarted |
| `healer_nodes_cordoned` | Nodes cordoned due to overload |
| `healer_incidents_active` | Currently active incidents |

---

## 📁 Project Structure

```
auto-healing-k8s/
│
├── healer/
│   ├── src/
│   │   ├── main.py              # Entry point - healing loop
│   │   ├── pod_healer.py        # Pod failure detection & remediation
│   │   ├── node_healer.py       # Node overload detection & remediation
│   │   ├── notifier.py          # Slack alert sender
│   │   ├── incident_logger.py   # Incident logging system
│   │   └── metrics.py           # Prometheus custom metrics
│   └── tests/
│       └── test_healer.py       # Unit tests
│
├── k8s/
│   ├── base/
│   │   ├── deployment.yaml      # Auto-healer deployment
│   │   ├── rbac.yaml            # ClusterRole & permissions
│   │   └── configmap.yaml       # Healer configuration
│   └── monitoring/
│       └── servicemonitor.yaml  # Prometheus scrape config
│
├── monitoring/
│   ├── dashboards/
│   │   └── incident-timeline.json  # Grafana dashboard
│   └── alerts/
│       └── healer-alerts.yaml      # Alert rules
│
├── scripts/
│   ├── deploy.sh                # Deploy healer to cluster
│   ├── simulate-failure.sh      # Test by creating failing pods
│   └── teardown.sh              # Remove all resources
│
├── .env.example                 # Environment variables template
├── Dockerfile                   # Container image
├── requirements.txt
└── README.md
```

---

## 👤 Author

**Vishnu Raj**
- 📧 rajvishnu693@gmail.com
- 💼 [LinkedIn](https://linkedin.com/in/vishnu-raj)
- 🐙 [GitHub](https://github.com/vishnuraj3107)

---

## 📄 License
MIT License — see [LICENSE](LICENSE) for details.
