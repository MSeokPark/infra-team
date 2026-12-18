# Orders API on Kubernetes

## Goal

Move the orders API from a VM to the company's shared Kubernetes cluster before the spring sale.

## Workloads

- `orders-api` Deployment, 1 replica, image `registry.example.com/orders-api:latest`, no resource requests or limits.
- The container runs with `privileged: true` because an old library needs to write to `/proc`.
- `orders-db` is PostgreSQL 14 as a single Pod with its data on a `hostPath` volume at `/data/pg` on whichever node it lands on.

## Access

- `orders-db` is exposed with a Service of type `LoadBalancer` so the reporting team can query it from their laptops.
- The API uses the namespace's `default` ServiceAccount, which was bound to `cluster-admin` last year to fix a deployment error.
- The database password and the card processor's API key are stored in a ConfigMap named `orders-config`.

## Traffic

- An Ingress sends `orders.example.com` to the API over plain HTTP; TLS is planned for after the sale.
- There are no NetworkPolicies in the namespace.

## Operations

- Deploys are done with `kubectl apply` from a developer's laptop.
- There are no database backups yet; the VM's old backups will be kept as they are.
- If the node running `orders-db` fails, an engineer will restart the Pod.
