# Deployment comparison: local vs two cloud options (one page)

Prices were checked on **16 Dec 2026** on the providers' pages (USD, on-demand, no free tier):
- DigitalOcean: [Droplets](https://www.digitalocean.com/pricing/droplets),
  [Managed PostgreSQL](https://docs.digitalocean.com/products/databases/postgresql/details/pricing/).
- AWS: [Fargate](https://aws.amazon.com/fargate/pricing/), [RDS db.t4g.medium](https://www.bytebase.com/dbcost/rds/instance/db.t4g.medium/).

| | Local Docker Compose (team laptop or self-hosted runner) | (1) One VM running compose (DigitalOcean Droplet) | (2) Managed containers + managed PostgreSQL (AWS ECS Fargate + RDS) |
|---|---|---|---|
| **What runs** | app, PostgreSQL, broker, workers, 3 mock billers in one `docker compose up` | the same compose file on a Basic 4 vCPU / 8 GB Droplet | 2 app tasks + worker tasks on Fargate, RDS PostgreSQL, Amazon MQ or a RabbitMQ task |
| **Monthly cost** | 0 (hardware already owned) | $48 Droplet (+ optional $15 managed PostgreSQL 1 GB, or $60 with a standby) | 2 tasks of 2 vCPU / 4 GB: 2 × (2 × $0.0405 + 4 × $0.00445) × 730 h ≈ **$144**, plus RDS db.t4g.medium ≈ **$47** (us-east-1, compute only), plus load balancer, storage and data transfer (not priced here) |
| **Scaling to 100 payments/s** | Limited by one laptop (our test box reached 50/s with everything on 4 vCPU) | Vertical only: a bigger Droplet (General Purpose 4 vCPU / 16 GB is $126) | Horizontal: more app tasks behind the load balancer; RDS can be resized |
| **Availability risk** | Laptop off = system off; no backups | One VM is one point of failure; snapshots are manual or paid | Tasks restart automatically across zones; RDS Multi-AZ (about double the RDS price) |
| **Data-loss risk** | Docker volume on one disk | Volume on one VM unless managed PostgreSQL is used | Automated RDS backups and point-in-time restore |
| **Security** | Not reachable from outside (fine for the course) | We patch the OS, firewall and TLS ourselves | IAM, security groups and managed TLS; more to configure correctly |
| **Vendor lock-in** | None | Low: plain Docker on Linux | Medium: ECS task definitions, IAM, RDS specifics |
| **Effort to operate** | Lowest | Low to medium (one server to look after) | Highest at the start (VPC, IAM, load balancer, secrets) |
| **How CI/CD deploys** | The CI pipeline's local deploy with health check and rollback (Member 4) | GitHub Actions over SSH: `docker compose pull && up -d`, health check, roll back to the previous image tag | GitHub Actions pushes the image to ECR and updates the ECS service; ECS rolls back when the health check fails |

## Recommendation
- **For the course:** local compose is enough. The brief needs a reproducible run with two
  commands and a demo, not public traffic, and it costs nothing.
- **For a real launch:** use option (2).
  - A payment system cannot lose its ledger or stop with one machine, so managed PostgreSQL
    (backups, Multi-AZ) and automatic task restarts are worth the price.
  - Horizontal scaling is also the only route to the 100 payments/s target, which one box did
    not reach in our test.
- **Cheap first step:** option (1) with DigitalOcean's managed PostgreSQL, if the budget is
  under about $100 a month.
