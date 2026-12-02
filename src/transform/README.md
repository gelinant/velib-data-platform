# src/transform/

Projet dbt responsable de la transformation analytique dans ClickHouse : structure les données brutes (`raw_velib`, chargées via le pipeline depuis S3/R2) en couches staging, intermediate, mart et analytics, avec tests et documentation inline.

## Sommaire

- [Architecture des couches](#architecture-des-couches)
- [Staging](#staging)
- [Intermediate](#intermediate)
- [Mart](#mart)
- [Analytics](#analytics)
- [Stratégies de matérialisation](#stratégies-de-matérialisation)
- [Détection des trajets](#détection-des-trajets)
- [Macros](#macros)
- [Tests et qualité](#tests-et-qualité)
- [Variables](#variables)

## Architecture des couches

Isolation physique par database ClickHouse — chaque couche expose ses objets dans une database dédiée, séparant les responsabilités et simplifiant la gestion des permissions.

```mermaid
flowchart TD
    raw["raw_velib\n(append-only)"] --> staging["staging_velib\n(stg_*)"]
    staging --> int["intermediate_velib\n(int_*)"]
    int --> mart["mart_velib\n(fct_*, agg_*, dim_*)"]
    mart --> analytics["analytics_velib\n(app_*)"]
    int --> analytics
```

Le mapping dataset ↔ schéma dbt est configuré dans `dbt_project.yml` :

```yaml
models:
  velib:
    staging:      { +schema: staging_velib }
    intermediate: { +schema: intermediate_velib }
    mart:         { +schema: mart_velib }
    analytics:    { +schema: analytics_velib }
```

## Staging

Un modèle par source amont. Rôle : typer les colonnes à partir du payload JSON, normaliser les noms, dédupliquer au sein d'un même run.

| Modèle | Grain | Source raw | Matérialisation |
|---|---|---|---|
| `stg_stations` | 1 ligne / station | `station_information` | view (référentiel) |
| `stg_station_status_gbfs` | 1 ligne / station / run | `station_status` | incremental |
| `stg_station_status_velib` | 1 ligne / station / run | `station_details` | incremental |
| `stg_bikes` | 1 ligne / vélo / run | `station_details` (double unnest stations → bikes) | incremental |

Les trois modèles snapshot (`stg_bikes`, `stg_station_status_*`) sont incrémentaux avec un filtre source `ingested_at > max(ingested_at)` : chaque run n'ingère que les nouveaux timestamps, aucune collision possible sur la clé unique `(entité, ingested_at)`.

`stg_stations` est matérialisé en vue car le référentiel est petit et recalculé en quasi-constant time.

## Intermediate

Modèles intermédiaires qui calculent les fenêtres temporelles et les jointures complexes mutualisées par plusieurs marts.

| Modèle | Contenu | Matérialisation |
|---|---|---|
| `int_bike_presence` | Série temporelle par vélo avec `lag` / `lead` sur `station_id`, `dock_position`, `ingested_at`. Base pour détecter les transitions. | incremental (7j lookback) |
| `int_bike_transitions` | Une ligne par mouvement détecté, classifié `trip` ou `workshop`. Voir [Détection des trajets](#détection-des-trajets). | view |
| `int_station_status_unified` | Jointure GBFS × Vélib' mobile via `station_code` + `ingested_at`, enrichie de `fill_ratio`, `is_empty`, `is_full`. | incremental (1j lookback) |
| `int_bike_latest` | Dernier snapshot par vélo (batterie, notation, cause de blocage). | view |
| `int_bike_trip_summary` | Agrégats de trajets par vélo sur tout l'historique. | view |

## Mart

Couche analytique exposée. Chaque mart répond à une famille de questions métier.

| Modèle | Grain | Finalité |
|---|---|---|
| `dim_date` | 1 ligne / jour | Spine calendaire pour remplir les jours sans événements dans les rollups. |
| `fct_trips` | 1 trajet détecté | Fait trajets, enrichi de `distance_m`, `is_same_station`, `is_dock_shuffle`. |
| `fct_workshop_visits` | 1 passage atelier | Vélos absents ≥ 36h puis revus. |
| `agg_trip_stats` | (heure × jour × type) | Stats descriptives (compte, moyenne, médiane, ratio trajets courts). |
| `agg_station_occupancy` | (station × heure × jour) | Heatmap d'occupation horaire. |
| `agg_bike_health_ranking` | 1 vélo | Score de santé composite et classement des vélos à problème. |

### Lignage complet

```mermaid
flowchart LR
    stg_stations --> int_station_status_unified
    stg_station_status_gbfs --> int_station_status_unified
    stg_station_status_velib --> int_station_status_unified
    int_station_status_unified --> agg_station_occupancy
    int_station_status_unified --> app_station_volatility

    stg_bikes --> int_bike_latest --> app_bike_current_state
    int_bike_latest --> agg_bike_health_ranking
    stg_bikes --> int_bike_presence --> int_bike_transitions

    int_bike_transitions --> fct_trips
    int_bike_transitions --> fct_workshop_visits

    fct_trips --> agg_trip_stats
    fct_trips --> int_bike_trip_summary --> agg_bike_health_ranking
    fct_trips --> app_daily_kpis
    fct_trips --> app_bike_daily_summary
    fct_workshop_visits --> app_daily_kpis
```

## Analytics

Couche applicative dédiée au dashboard Streamlit. Les modèles `app_*` sont des projections pré-agrégées optimisées pour un consommateur spécifique — ils ne modélisent pas un concept métier mais servent une interface.

| Modèle | Grain | Matérialisation | Finalité |
|---|---|---|---|
| `app_daily_kpis` | 1 ligne / jour | incremental (7j lookback) | KPIs quotidiens (trajets, ateliers, flotte active). |
| `app_bike_daily_summary` | 1 ligne / vélo / jour | incremental (7j lookback) | Historique par vélo, leaderboard journalier. |
| `app_station_volatility` | 1 ligne / station | table | Classement des stations par volatilité / stabilité du `fill_ratio`. |
| `app_bike_current_state` | 1 ligne / vélo | view | Dernier état connu de chaque vélo avec sa station. |

Convention de nommage : le préfixe `app_` distingue ces projections applicatives des marts métier Kimball (`fct_`, `agg_`, `dim_`). Les deux conventions cohabitent dans des datasets séparés (`mart_velib` vs `analytics_velib`).

## Stratégies de matérialisation

Trois stratégies cohabitent, chacune choisie selon le grain et la nature des données traitées.

### Incremental merge — staging snapshot

Les modèles `stg_bikes`, `stg_station_status_gbfs` et `stg_station_status_velib` ingèrent un nouveau lot de timestamps à chaque run. Le filtre `ingested_at > max(target)` garantit que la source n'apporte jamais d'`ingested_at` déjà présent en cible, ce qui permet un `merge` sur clé `(entité, ingested_at)` au comportement strictement additif. Avantage : l'idempotence du merge protège contre les doubles exécutions sans coût de scan sur l'historique.

### Incremental `insert_overwrite` — intermediate et faits

Les modèles qui s'appuient sur des fenêtres glissantes (`lag` / `lead` sur `ingested_at` dans `int_bike_presence`) ou sur des lookbacks (`fct_trips`, `fct_workshop_visits` qui attendent la réapparition d'un vélo) utilisent `incremental_strategy: insert_overwrite` avec une liste **statique** de partitions :

```python
{{ config(
    materialized='incremental',
    incremental_strategy='insert_overwrite',
    partition_by={'field': '<ts>', 'data_type': 'timestamp', 'granularity': 'day'},
    partitions=days_back_partitions(7),
    cluster_by=['...']
) }}
```

À chaque run, dbt :

1. Calcule la requête source filtrée sur la même fenêtre calendaire (`>= current_date - N`).
2. Remplace intégralement les N dernières partitions journalières de la cible par le résultat.
3. Laisse les partitions plus anciennes intactes.

Bénéfices :

- **Reproductibilité au niveau partition.** Un rerun sur une plage donnée produit exactement le même état final, indépendamment de l'historique d'exécution.
- **Tolérance aux bordures de fenêtre.** Les valeurs de `lead()` se mettent à jour naturellement quand un événement aval arrive (ex : bike qui réapparaît après un passage atelier).
- **Performance.** Écriture séquentielle par partition, pas de match row-par-row, coût linéaire en volume de la fenêtre.
- **Indépendance au contenu de la cible.** La fenêtre est bornée par des dates calendaires (`timestamp_trunc(current_timestamp, day) - N day`), jamais par `max(this)`, ce qui rend la logique prédictible.

Fenêtres retenues :

| Modèle | Lookback | Justification |
|---|---|---|
| `int_bike_presence` | 7 jours | Couvre le seuil workshop (36h) avec marge pour les retours différés. |
| `int_station_status_unified` | 1 jour | Suffisant pour rattraper un éventuel retard d'une des deux sources jointes. |
| `fct_trips` | 7 jours | Aligné sur `int_bike_presence`. |
| `fct_workshop_visits` | 7 jours | Aligné sur `int_bike_presence`. |

### Table — marts agrégés

`agg_trip_stats`, `agg_station_occupancy`, `agg_bike_health_ranking`, `app_station_volatility`, `dim_date` sont recalculés intégralement à chaque run. Leur grain agrégé (< 100 k lignes) rend le coût marginal et élimine la gestion de fenêtres pour les rankings et rollups.

## Détection des trajets

Un trajet est détecté lorsqu'un vélo change d'état entre deux observations consécutives. Trois patterns sont couverts pour refléter la diversité des mouvements réels.

### Pattern 1 — Changement de station

```
T=0    bike @ station A
T=5    bike @ station B    →  trajet A → B
```

Le cas direct : un vélo emprunté à une station et rendu à une autre.

### Pattern 2 — Absence temporaire, retour à la même station

```
T=0    bike @ station A
T=5    bike absent de l'API
T=10   bike @ station A    →  trajet A → A (gap > cadence × 1.5)
```

Un vélo emprunté puis rendu à la station de départ après un trajet en boucle. Détecté par un gap d'observation supérieur à `ingestion_cadence_minutes × 1.5` (≈ 7.5 min), qui distingue une absence réelle d'une simple présence continue.

### Pattern 3 — Changement de `dock_position`

```
T=0    bike @ station A, dock 17
T=5    bike @ station A, dock 18    →  trajet A → A (dock différent)
```

Un vélo retiré et re-docké sur un autre emplacement dans la même station entre deux cycles d'ingestion, sans trace de gap. Le changement de `dock_position` est une preuve matérielle d'un cycle emprunt-restitution.

### Implémentation

Dans `int_bike_transitions` :

```sql
where
    arrival_station_id != departure_station_id
    or gap_duration_s > cast({{ var('ingestion_cadence_minutes') }} * 60 * 1.5 as int64)
    or (
        departure_dock_position is not null
        and arrival_dock_position is not null
        and departure_dock_position != arrival_dock_position
    )
```

La colonne `dock_position` est propagée depuis `stg_bikes` jusqu'à `fct_trips` pour exposer le détail aux consommateurs. `fct_trips` expose `is_same_station` comme flag dérivé.

## Macros

`macros/days_back_partitions.sql` — génère la liste d'expressions SQL pour `insert_overwrite` :

```sql
{{ days_back_partitions(7) }}
-- [ timestamp_sub(timestamp_trunc(current_timestamp, day), interval 0 day),
--   ...,
--   timestamp_sub(timestamp_trunc(current_timestamp, day), interval 7 day) ]
```

`macros/generate_schema_name.sql` — convention projet pour que le nom de schéma défini par modèle (`+schema`) soit utilisé tel quel, sans préfixage par la target.

## Tests et qualité

### Tests dbt

Tests génériques (`unique`, `not_null`, `accepted_values`, `relationships`) déclarés dans les `schema.yml` de chaque couche. Tests singuliers custom dans `tests/` (assertions métier spécifiques). Exécution via `dbt test`, intégrée au pipeline `dbt build`.

### Lint SQL

`sqlfluff` configuré via `.sqlfluff` à la racine du dépôt :

```ini
[sqlfluff]
dialect = clickhouse
templater = jinja

[sqlfluff:templater:jinja]
apply_dbt_builtins = True
load_macros_from_path = src/transform/macros
```

Le templater résout les macros projet pour pouvoir linter les fichiers contenant `{{ days_back_partitions(...) }}`.

## Variables

Définies dans `dbt_project.yml`, configurables via `--vars` à l'invocation.

| Variable | Défaut | Rôle |
|---|---|---|
| `workshop_threshold_hours` | 36 | Seuil au-delà duquel une absence est classifiée passage atelier. |
| `ingestion_cadence_minutes` | 5 | Cadence nominale des snapshots. Utilisé pour la détection de trajets et le seuil dock shuffle (2 cycles). |
| `weight_battery` | 0.25 | Pondération du score batterie dans `agg_bike_health_ranking`. |
| `weight_rating` | 0.20 | Pondération du score notation. |
| `weight_same_station` | 0.20 | Pondération du ratio retours même station. |
| `weight_idle` | 0.15 | Pondération de l'inactivité (heures depuis le dernier trajet). |
| `weight_block` | 0.20 | Pondération du flag blocage. |
