# Metricool - CSV Generator per Social Media

## Panoramica

Automazione della pubblicazione di contenuti social media tramite Metricool, utilizzando file CSV generati da fogli Excel pre-configurati con link Dropbox ai media.

## Workflow

```
1. Video/Immagini salvati su Dropbox
          |
2. LinkGeneratorDropbox.py genera lista link con dl=1
          |
3. Link inseriti nei file Excel
          |
4. Excel esportati in CSV
          |
5. CSV caricati su Metricool
          |
6. Metricool pubblica su Facebook, Instagram, Threads
```

## Script Principali

### LinkGeneratorDropbox.py (~1182 righe)
- Sistema multi-token per gestire piu app Dropbox
- Navigazione interattiva tra cartelle
- Generazione parallela di link con rate limiting intelligente (8 req/s max)
- ThreadPoolExecutor con 5 worker
- Statistiche dettagliate e progress bar con Rich
- Output: file .txt con lista di link condivisi Dropbox
- Ordinamento alfabetico cartelle e link output

## File Excel Metricool

- **Metricool - PlanetSnaps.xlsx** - Post per PlanetSnaps (Facebook, Instagram, Threads)
- **Metricool - DISC.xlsx** - Post per DISC
- **Metricool - Clipcrushing (IG, TT, YT).xlsx** - 184 righe, caption personalizzate con engagement hooks
- **Metricool - WaifuLullabies (IG, TT, PIN).xlsx** - 148 righe, narrazioni cyberpunk/anime

## Struttura Colonne Excel Metricool

Schema standard con 70 colonne: Text, Date, Time, Draft, piattaforme (Facebook, Twitter/X, LinkedIn, Instagram, Pinterest, TikTok, Youtube, Threads, Bluesky), Picture Url 1-10, configurazioni piattaforme specifiche, Brand name.

## File Configurazione

- **dropbox_apps.json** - Configurazione sistema multi-app con OAuth2 refresh token
- **dropbox_tokens.txt** - Token OAuth formato JSON legacy

## Note Tecniche

- **Dipendenze**: dropbox, requests, rich (opzionale)
- **Autenticazione**: OAuth2 con refresh token + sistema multi-app
- **Parallelizzazione**: ThreadPoolExecutor con 5 worker
