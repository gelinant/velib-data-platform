# src/load/

Couche de chargement : upload des payloads bruts vers un stockage objet
S3-compatible (Garage sur la data machine, ou Cloudflare R2), puis insertion dans les
tables brutes ClickHouse.

## Modules

### `s3.py`

Upload d'un payload JSON vers un bucket S3 selon une convention de nommage
stable.

```
s3://<bucket>/<table>/<YYYY/MM/DD>/<HHMMSS>.jsonl
```

Le payload est encapsulé dans une enveloppe structurée avant upload :

```json
{
  "table_name": "station_status",
  "ingested_at": "2026-04-17T09:25:00Z",
  "record_count": 1410,
  "size_bytes": 482315,
  "payload": { ... JSON natif de la source ... }
}
```

Le client cible un endpoint S3 configurable via `S3_ENDPOINT_URL` :
`http://127.0.0.1:3900` (Garage) sur la plateforme, ou l'endpoint Cloudflare R2. Les deux
parlent l'API S3, aucun changement de code n'est requis pour basculer.

### `clickhouse.py`

Lit l'enveloppe brute et insère une ligne dans la table ClickHouse de la
source (`raw_velib.<station_information | station_status | station_details>`).
Seul le champ `payload` de l'enveloppe est persisté : les colonnes
`table_name`, `ingested_at`, `record_count` et `size_bytes` deviennent des
colonnes top-level de la table.

## Schéma des tables raw

Les trois tables `raw_velib.station_information / station_status /
station_details` partagent le même schéma :

| Colonne | Type ClickHouse | Description |
|---|---|---|
| `table_name` | String | Nom logique de la source (redondant, utile en cas d'union). |
| `ingested_at` | DateTime64(3, 'UTC') | Horodatage UTC du run d'extraction. |
| `record_count` | UInt32 | Nombre d'éléments dans le payload (dérivé côté extract). |
| `size_bytes` | UInt32 | Taille du payload brut en octets. |
| `payload` | String | Payload JSON intégral de la source. |

Les tables sont créées au premier démarrage de ClickHouse via le DDL monté
dans `deploy/clickhouse/init/01_raw.sql`.

## Principes de design

**Dissociation storage / compute.** Le chargement n'accède pas à la source :
il lit le payload depuis S3. L'extraction et le chargement sont deux étapes
distinctes, relançables indépendamment (l'orchestration Airflow les sépare).

**Idempotence par horodatage.** La combinaison `(table_name, ingested_at)`
identifie de manière unique un payload. Un rejeu crée une nouvelle ligne avec
un nouveau timestamp, aucun écrasement silencieux.

**Payload en JSON stocké en String.** ClickHouse parse le payload avec ses
fonctions `JSONExtract*` dans la couche staging dbt, sans parsing côté client.