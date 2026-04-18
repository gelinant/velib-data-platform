# terraform/

Description complète de l'infrastructure Google Cloud du projet : datasets BigQuery, bucket GCS, Artifact Registry, Cloud Run Jobs, Cloud Workflows, Cloud Scheduler, IAM, Secret Manager.

L'objectif est qu'un projet GCP vierge puisse être provisionné intégralement via `terraform apply`, sans étape manuelle en dehors de l'authentification initiale.

## Organisation des fichiers

| Fichier | Contenu |
|---|---|
| `main.tf` | Provider Google Cloud, paramètres globaux. |
| `variables.tf` | Variables d'entrée (project_id, region, environment, scheduler_cron…). |
| `versions.tf` | Versions minimales requises (Terraform ≥ 1.5, provider Google). |
| `apis.tf` | Activation des APIs GCP nécessaires (Cloud Run, Workflows, BigQuery, Artifact Registry, Secret Manager, Cloud Scheduler). |
| `bigquery.tf` | Datasets `raw_velib`, `staging_velib`, `intermediate_velib`, `mart_velib`, `analytics_velib`. |
| `storage.tf` | Bucket GCS pour le landing des payloads bruts. |
| `cloud_run.tf` | Artifact Registry Docker + Cloud Run Jobs `velib-extract` et `velib-dbt`. |
| `workflows.tf` | Workflow `velib-elt-pipeline` qui enchaîne extract → dbt. |
| `scheduler.tf` | Cloud Scheduler cron qui déclenche le Workflow. |
| `secrets.tf` | Secret Manager pour les credentials Vélib, injectés en runtime dans Cloud Run. |
| `iam.tf` | Comptes de service, bindings de permissions, rôles minimaux. |
| `outputs.tf` | Outputs exportés (URI de l'image Docker, URL du repo Artifact Registry, IDs des ressources clés). |
| `bootstrap/` | Stack Terraform amorce : crée le backend GCS d'état et le compte de service CI. À exécuter une seule fois avant `terraform apply` principal. |

## Ressources provisionnées

### Datasets BigQuery

Cinq datasets indépendants, tous localisés dans la même région pour éviter les transferts inter-régions :

- `raw_velib` : tables append-only alimentées par le job extract.
- `staging_velib` : couche de typage dbt.
- `intermediate_velib` : couche intermédiaire dbt.
- `mart_velib` : couche analytique métier dbt (faits, dimensions, agrégats Kimball).
- `analytics_velib` : projections pré-agrégées pour le dashboard Streamlit (`app_*`).

La séparation physique permet d'attribuer des permissions par couche (lecture seule sur raw pour les analystes, lecture seule sur analytics pour l'app Streamlit).

### Storage

Un bucket GCS unique reçoit les payloads JSON sous le préfixe `<table>/<YYYY-MM-DD>/<HH-MM-SS>.json`. Le bucket est localisé dans la même région que les datasets BigQuery pour éviter les frais de transfert lors du `LoadJob`.

### Artifact Registry

Un repository Docker `velib-platform` dans la même région. Une seule image `velib-pipeline:latest` est publiée et partagée entre les deux Cloud Run Jobs.

### Cloud Run Jobs

Deux jobs éphémères, différenciés par leur `command` :

| Job | Commande | Rôle |
|---|---|---|
| `velib-extract` | `python -m src.pipeline` | Extraction HTTP + upload GCS + chargement BigQuery |
| `velib-dbt` | `dbt build --project-dir src/transform --profiles-dir src/transform` | Run + tests des modèles dbt |

Les deux pointent sur la même image. Variables d'environnement : `GCP_PROJECT`, `RAW_BUCKET_NAME`, `BQ_DATASET_RAW` ; secrets Vélib injectés via Secret Manager.

### Cloud Workflows

`velib-elt-pipeline` enchaîne séquentiellement l'exécution des deux Cloud Run Jobs. Le Workflow est responsable de la propagation des erreurs : si `extract` échoue, `dbt` n'est pas déclenché.

### Cloud Scheduler

Un cron job `velib-elt-trigger` au schedule `*/5 * * * *` (paramétrable via la variable `scheduler_cron`). Il invoque le Workflow par appel HTTP authentifié en OAuth avec le compte de service orchestrator.

### Secret Manager

Stocke les credentials Vélib (`VELIB_LOGIN`, `VELIB_PASSWORD`). Les secrets sont référencés par nom dans la définition Cloud Run Job, injectés comme variables d'environnement au démarrage du conteneur. Aucun secret n'est stocké dans le code ou dans Terraform (les valeurs se rentrent manuellement dans le SM après `terraform apply`).

## Modèle IAM

Principe de moindre privilège : un compte de service par rôle fonctionnel, permissions ciblées.

| Compte de service | Rôles principaux | Utilisation |
|---|---|---|
| `extract-sa` | Storage Object Admin (bucket raw), BigQuery Data Editor (raw_velib), Secret Accessor | Job `velib-extract` |
| `dbt-sa` | BigQuery Data Editor (staging, intermediate, mart, analytics), BigQuery Data Viewer (raw) | Job `velib-dbt` |
| `orchestrator-sa` | Cloud Run Invoker, Workflows Invoker | Scheduler → Workflow → Cloud Run Jobs |
| `ci-sa` | Artifact Registry Writer | Push des images Docker depuis la CI ou en local |

Aucun compte ne dispose de rôle projet-wide (`owner`, `editor`) : toutes les permissions sont attachées à la ressource concernée.

## Bootstrap

Le sous-dossier `bootstrap/` contient une stack Terraform minimale qui provisionne :

- Le bucket GCS qui stockera l'état Terraform principal.
- Le compte de service CI avec les permissions nécessaires pour pousser des images.

À exécuter une fois au démarrage d'un nouveau projet GCP :

```bash
cd terraform/bootstrap
terraform init
terraform apply
```

Les outputs (notamment le nom du bucket d'état) sont ensuite référencés dans `terraform/main.tf` pour initialiser le backend distant du stack principal.

## Variables principales

| Variable | Exemple | Description |
|---|---|---|
| `project_id` | `velib-data-platform` | ID du projet GCP cible. |
| `region` | `europe-west1` | Région GCP commune à toutes les ressources. |
| `environment` | `prod` | Label appliqué aux ressources, utile pour les dashboards de coût. |
| `scheduler_cron` | `*/5 * * * *` | Cadence du pipeline. |
| `scheduler_timezone` | `Europe/Paris` | Timezone du cron. |

Valeurs par défaut dans `variables.tf`, surcharge via `terraform.tfvars` (non versionné, un exemple est fourni dans `terraform.tfvars.example`).

## Commandes usuelles

```bash
# Initialisation (première fois)
cd terraform/bootstrap && terraform init && terraform apply
cd .. && terraform init

# Plan et apply
terraform plan
terraform apply

# Inspection
terraform output                      # tous les outputs
terraform output -raw docker_image    # URI de l'image Docker
```

## Notes d'exploitation

**Latest tag.** Les Cloud Run Jobs référencent l'image avec le tag `:latest`. Un `docker push` met à jour le tag ; la prochaine exécution du job consomme l'image fraîche sans modifier Terraform. Cette convention simplifie les déploiements fréquents au prix d'une perte de traçabilité fine par version — acceptable pour un environnement unique.

**Rétention raw.** Une partition expiration peut être configurée au niveau dataset (`default_partition_expiration_ms`) pour auto-supprimer les anciennes partitions du raw au-delà d'une durée donnée. Utile pour contrôler les coûts de stockage à long terme sur un pipeline haute fréquence.

**Coût.** Dimensionné pour rester dans le free tier GCP pour un usage personnel ou portfolio : Cloud Run (180 000 vCPU-s/mois gratuits), BigQuery (10 GB stockage + 1 TB queries/mois gratuits), Cloud Scheduler (3 jobs gratuits).
