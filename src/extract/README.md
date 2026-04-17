# src/extract/

Couche d'extraction : clients HTTP pour les sources de données Vélib' et upload des payloads bruts vers Google Cloud Storage.

## Sources ingérées

| Module | Endpoint | Contenu | Fréquence |
|---|---|---|---|
| `opendata.py` | GBFS `station_information` (opendata.paris.fr) | Référentiel stations (coordonnées, capacité, nom) | 5 min |
| `opendata.py` | GBFS `station_status` (opendata.paris.fr) | Disponibilités temps réel par station (nb vélos, docks, flags) | 5 min |
| `velib.py` | `station_details` (backend applicatif Vélib') | Snapshot enrichi : état opérationnel, densité, liste nominative des vélos avec batterie, notation, dock | 5 min |

Les deux premières sources sont standardisées (spécification GBFS) et servent de base factuelle. La troisième fournit l'identification individuelle des vélos (`bikeName`) — clé indispensable pour détecter les trajets en agrégeant les présences consécutives.

## Architecture de l'extraction

```
┌─────────────────┐
│ Source HTTP     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐    appel unique par source et par run
│ fetch()         │    retourne le JSON natif, aucune transformation
└────────┬────────┘
         │
         ▼
┌─────────────────┐    upload(gcs_client, bucket, data, table, now)
│ load/gcs.py     │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────────┐
│ gs://<bucket>/<table>/<YYYY-MM-DD>/     │
│   <HH-MM-SS>.json                       │
└─────────────────────────────────────────┘
```

Chaque run capture `now = datetime.now(UTC)` une seule fois, utilisé comme nom de fichier (`HH-MM-SS.json`), préfixe de dossier (`YYYY-MM-DD/`) et clé `ingested_at` injectée dans le payload avant upload. Cette atomicité garantit que tous les snapshots d'un même run partagent exactement le même timestamp.

## Modules

### `opendata.py`

Client pour les endpoints publics GBFS de Paris opendata.

- `ENDPOINTS` : mapping `table_name → URL` (un item par table cible).
- `fetch(endpoint)` : `GET` HTTP avec gestion d'erreur, parsing JSON.

Aucune authentification requise.

### `velib.py`

Client pour le backend applicatif Vélib'.

- `login()` : authentification OAuth, retourne un token d'accès.
- `fetch_all_station_details(token)` : récupère la liste exhaustive des stations avec leurs vélos.
- `is_configured()` : vérifie la présence des credentials dans l'environnement (permet de skipper proprement en dev local si non renseignés).

Utilise [`curl-cffi`](https://github.com/lexiforest/curl-cffi) pour le support TLS avancé côté client HTTP. Les credentials sont lus depuis les variables d'environnement `VELIB_LOGIN` / `VELIB_PASSWORD`, injectées en production via Secret Manager.

## Principes de design

**Extraction pure.** Les fonctions `fetch()` retournent le JSON brut sans transformation. Toute la logique de parsing et de typage est repoussée en aval (couche staging dbt). Objectif : conserver les payloads fidèles à la source pour permettre tout reparsing ultérieur en cas de changement de schéma amont.

**Atomicité du snapshot.** Un seul `now` par run, identique pour toutes les sources. Si une source échoue et est rejouée plus tard, elle aura un timestamp différent — impossible de confondre avec le run initial.

**Isolation par source.** L'échec d'une source ne bloque pas les autres. La fonction `extract_station_details` est en particulier conditionnée à la disponibilité des credentials : un run local sans secrets ingère ce qui est possible sans échouer.

**Pas de retry côté extract.** La politique de retry est déléguée à Cloud Workflows / Cloud Scheduler, avec une fréquence élevée (5 min) qui rend tolérable l'échec d'un run isolé.

## Tests

Les clients sont couverts dans `tests/test_opendata.py` et `tests/test_velib.py` avec mocking HTTP. La fonction d'intégration `extract_to_gcs` est testée dans `tests/test_pipeline.py`.
