# Kubernetes Staging Architecture

## What It Does

Provides declarative Kubernetes staging manifests under `k8s/` for horizontal scaling (`HorizontalPodAutoscaler`), self-healing probes, zero-downtime disruptions (`PodDisruptionBudget`), dedicated Alembic migration Jobs, and network isolation (`NetworkPolicy`).

> [!IMPORTANT]
> Production remains on Vercel (frontend CDN) and Render (`render.yaml`, managed PostgreSQL + FastAPI). Kubernetes manifests target local staging clusters (`kind` or `minikube`) and require explicit infrastructure approval before any managed cloud cluster rollout.

## Implemented Files

- `k8s/namespace.yaml`: `vael-staging` namespace
- `k8s/configmap.yaml`: Non-secret runtime configuration & service DNS URLs
- `k8s/secret.example.yaml`: Secret template (replace placeholders or generate with `kubectl create secret`)
- `k8s/postgres.yaml`: `StatefulSet` + 5Gi `PVC` + internal `ClusterIP` Service `postgres`
- `k8s/redis.yaml`: `Deployment` + `ClusterIP` Service `redis`
- `k8s/migrate-job.yaml`: Pre-rollout `Job` executing `alembic upgrade head` under non-root UID `10001`
- `k8s/backend.yaml`: `Deployment` (`replicas: 2`), `startupProbe`, `livenessProbe`, `readinessProbe`, resource requests/limits, `ClusterIP Service vael-backend`, `HPA` (`minReplicas: 2`, `maxReplicas: 6`, target 70% CPU), `PDB` (`minAvailable: 1`)
- `k8s/frontend.yaml`: `Deployment` + `ClusterIP Service vael-frontend`
- `k8s/ingress.yaml`: Nginx Ingress routing `/api` to `vael-backend:8000` (85m upload body limit) and `/` to `vael-frontend:8080`
- `k8s/networkpolicy.yaml`: Restricts ingress on `postgres` and `redis` pods strictly to `vael-backend` and `vael-migrate`

## Local Cluster Commands (`kind` / `minikube`)

```powershell
# 1. Start local cluster and load images
kind create cluster --name vael-staging
docker build -f backend/Dockerfile -t vael-backend:staging .
docker build -f Dockerfile.frontend -t vael-frontend:staging .
kind load docker-image vael-backend:staging vael-frontend:staging --name vael-staging

# 2. Apply namespace, config, secrets (from CLI), and data tier
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl -n vael-staging create secret generic vael-secrets --from-literal=POSTGRES_USER=postgres --from-literal=POSTGRES_PASSWORD=stagingpass --from-literal=DATABASE_URL=postgresql+psycopg://postgres:stagingpass@postgres.vael-staging.svc.cluster.local:5432/vael_ecommerce --from-literal=SECRET_KEY=staging-secret-key-at-least-32-chars-long
kubectl apply -f k8s/postgres.yaml -f k8s/redis.yaml -f k8s/networkpolicy.yaml

# 3. Run Alembic migration Job once before backend pods
kubectl apply -f k8s/migrate-job.yaml
kubectl -n vael-staging wait --for=condition=complete job/vael-alembic-migrate --timeout=120s

# 4. Deploy backend, frontend, ingress, HPA, and PDB
kubectl apply -f k8s/backend.yaml -f k8s/frontend.yaml -f k8s/ingress.yaml
kubectl -n vael-staging get pods,svc,ingress,hpa

# Teardown staging cluster safely
kind delete cluster --name vael-staging
```
