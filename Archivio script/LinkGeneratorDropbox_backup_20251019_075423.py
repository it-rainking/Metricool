import sys
import subprocess
import os

# --------------------------
# Verifica/installa dipendenze
# --------------------------
def ensure_dependencies():
    packages = ["dropbox", "requests"]
    for pkg in packages:
        try:
            __import__(pkg)
        except ImportError:
            print(f"⚠️ Pacchetto {pkg} non trovato. Installo...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])

ensure_dependencies()

import dropbox
import webbrowser
from urllib.parse import urlencode
import json
import time
from datetime import datetime

# --------------------------
# Importa Rich se disponibile
# --------------------------
try:
    from rich.console import Console
    from rich.table import Table
    console = Console()
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False
    print("💡 Suggerimento: installa 'rich' per output colorato (pip install rich)")

# --------------------------
# Funzioni di output formattato
# --------------------------
def rich_print_success(msg):
    if RICH_AVAILABLE:
        console.print(f"✅ [green]{msg}[/green]")
    else:
        print(f"✅ {msg}")

def rich_print_warning(msg):
    if RICH_AVAILABLE:
        console.print(f"⚠️ [yellow]{msg}[/yellow]")
    else:
        print(f"⚠️ {msg}")

def rich_print_error(msg):
    if RICH_AVAILABLE:
        console.print(f"❌ [red]{msg}[/red]")
    else:
        print(f"❌ {msg}")

def generate_final_report(stats):
    """Genera report finale con statistiche dettagliate"""
    total_files = stats['total_files']
    success_count = stats['success_count']
    failed_count = stats['failed_count']
    output_file = stats['output_file']
    elapsed_time = stats['elapsed_time']
    failed_files = stats.get('failed_files', [])

    success_rate = (success_count / total_files * 100) if total_files > 0 else 0

    print("\n" + "="*60)
    if RICH_AVAILABLE:
        console.print("[bold cyan]📊 REPORT FINALE[/bold cyan]")
    else:
        print("📊 REPORT FINALE")
    print("="*60)

    print(f"\n📁 File processati: {total_files}")

    if success_count > 0:
        rich_print_success(f"Link generati: {success_count}/{total_files} ({success_rate:.1f}%)")

    if failed_count > 0:
        rich_print_error(f"Link falliti: {failed_count}")
        if failed_files:
            print("\n   File con errori:")
            for filename in failed_files[:10]:  # Mostra max 10
                print(f"   • {filename}")
            if len(failed_files) > 10:
                print(f"   ... e altri {len(failed_files) - 10} file")

    # Tempo totale
    hours, remainder = divmod(int(elapsed_time), 3600)
    minutes, seconds = divmod(remainder, 60)
    time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}" if hours > 0 else f"{minutes:02d}:{seconds:02d}"
    print(f"\n⏱  Tempo totale: {time_str}")

    # File output
    if success_count > 0:
        rich_print_success(f"File salvato: {output_file}")

    print("="*60 + "\n")

def display_folders_table(folders):
    """Visualizza cartelle in una tabella Rich formattata"""
    if not RICH_AVAILABLE:
        # Fallback a visualizzazione semplice
        for i, (name, path) in enumerate(folders, 1):
            print(f"{i}. {name}")
        return

    table = Table(title="[bold cyan]📁 Cartelle disponibili in Dropbox[/bold cyan]", show_header=True, header_style="bold white")
    table.add_column("#", justify="center", style="bold cyan", width=4)
    table.add_column("Nome Cartella", justify="left", style="green", min_width=30)
    table.add_column("Path", justify="left", style="dim", min_width=20)

    for i, (name, path) in enumerate(folders, 1):
        table.add_row(str(i), name, path)

    console.print(table)

# Inserisci il tuo access token
ACCESS_TOKEN = ""

# Configurazione OAuth Dropbox
DROPBOX_TOKEN_FILE = "TOKEN_DROPBOX.txt"
DROPBOX_REFRESH_FILE = "dropbox_tokens.txt"
CLIENT_ID = "do7jidmz2zxyy7e"
CLIENT_SECRET = "3ug53hclqhf4cde"
REDIRECT_URI = "http://localhost"

# --------------------------
# PROGRESS BAR CON RICH (COMMENTATO - DA ATTIVARE SE NECESSARIO)
# --------------------------
# from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn, MofNCompleteColumn
#
# def create_progress_bar():
#     """Crea progress bar avanzata con Rich"""
#     return Progress(
#         SpinnerColumn(),
#         TextColumn("[progress.description]{task.description}"),
#         BarColumn(),
#         TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
#         MofNCompleteColumn(),
#         TimeElapsedColumn()
#     )
#
# # Esempio di utilizzo nella funzione main():
# # with create_progress_bar() as progress:
# #     task = progress.add_task("Generazione link...", total=len(files))
# #     for file_metadata in files:
# #         url = get_or_create_link(dbx, file_metadata)
# #         if url:
# #             f.write(f"{url}\n")
# #         progress.update(task, advance=1)

# --------------------------
# SISTEMA DI LOGGING COMPLETO (COMMENTATO - DA ATTIVARE SE NECESSARIO)
# --------------------------
# import logging
# from datetime import datetime
# import traceback
#
# def setup_comprehensive_logging():
#     """Configura sistema di logging completo per diagnosi errori"""
#     log_filename = f"dropbox_links_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
#     logging.basicConfig(
#         level=logging.DEBUG,
#         format='%(asctime)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
#         handlers=[
#             logging.FileHandler(log_filename, encoding='utf-8'),
#             logging.StreamHandler(sys.stdout)
#         ]
#     )
#     logger = logging.getLogger(__name__)
#     logger.info("="*80)
#     logger.info("INIZIO SESSIONE DROPBOX LINK GENERATION")
#     logger.info("="*80)
#     return logger, log_filename
#
# def log_function_entry(func_name, **kwargs):
#     """Log entrata in una funzione con parametri"""
#     logger = logging.getLogger(__name__)
#     logger.info(f">>> ENTRATA FUNZIONE: {func_name}")
#     for key, value in kwargs.items():
#         if 'token' in key.lower():
#             logger.info(f"    {key}: [MASCHERATO]")
#         else:
#             logger.info(f"    {key}: {str(value)[:200]}")
#
# def log_function_exit(func_name, result=None, error=None):
#     """Log uscita da una funzione con risultato o errore"""
#     logger = logging.getLogger(__name__)
#     if error:
#         logger.error(f"<<< USCITA FUNZIONE: {func_name} - ERRORE: {error}")
#         logger.error(f"Traceback: {traceback.format_exc()}")
#     else:
#         logger.info(f"<<< USCITA FUNZIONE: {func_name} - SUCCESS")
#
# def log_api_request(endpoint, payload=None):
#     """Log dettagliato delle richieste API"""
#     logger = logging.getLogger(__name__)
#     logger.info(f">>> API REQUEST: {endpoint}")
#     if payload:
#         logger.info(f"    Payload: {payload}")
#
# def log_api_response(endpoint, status_code, response_data=None, error=None):
#     """Log dettagliato delle risposte API"""
#     logger = logging.getLogger(__name__)
#     logger.info(f"<<< API RESPONSE: {endpoint} - Status: {status_code}")
#     if error:
#         logger.error(f"    Errore: {error}")


# --------------------------
# SISTEMA OAUTH DROPBOX COMPLETO
# --------------------------
def setup_oauth_flow():
    """Setup completo OAuth2 con refresh token"""
    import requests

    rich_print_warning("Configurazione OAuth Dropbox con refresh token")

    # Step 1: Genera URL autorizzazione
    auth_params = {
        'client_id': CLIENT_ID,
        'response_type': 'code',
        'redirect_uri': REDIRECT_URI,
        'token_access_type': 'offline'  # Richiede refresh token
    }
    auth_url = f"https://www.dropbox.com/oauth2/authorize?{urlencode(auth_params)}"

    print("\n1. Apri questo URL nel browser (si aprirà automaticamente):")
    print(f"   {auth_url}\n")

    webbrowser.open(auth_url)

    print("2. Autorizza l'applicazione")
    print("3. Copia il codice dalla URL finale (dopo 'code=')\n")

    auth_code = input("Incolla il codice qui: ").strip()

    # Step 2: Scambia code per tokens
    token_url = "https://api.dropboxapi.com/oauth2/token"
    token_data = {
        'code': auth_code,
        'grant_type': 'authorization_code',
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET,
        'redirect_uri': REDIRECT_URI
    }

    try:
        response = requests.post(token_url, data=token_data)
        response.raise_for_status()
        tokens = response.json()

        # Salva access token e refresh token
        access_token = tokens['access_token']
        refresh_token = tokens['refresh_token']

        with open(DROPBOX_REFRESH_FILE, 'w') as f:
            json.dump({
                'access_token': access_token,
                'refresh_token': refresh_token
            }, f)

        rich_print_success("OAuth configurato con successo!")
        rich_print_success(f"Token salvato in {DROPBOX_REFRESH_FILE}")

        return access_token

    except Exception as e:
        rich_print_error(f"Errore durante OAuth flow: {e}")
        return None

def refresh_dropbox_token():
    """Rinnova automaticamente access token usando refresh token"""
    import requests

    try:
        with open(DROPBOX_REFRESH_FILE, 'r') as f:
            tokens = json.load(f)

        refresh_token = tokens.get('refresh_token')
        if not refresh_token:
            rich_print_error("Refresh token non trovato")
            return None

        # Richiedi nuovo access token
        token_url = "https://api.dropboxapi.com/oauth2/token"
        token_data = {
            'grant_type': 'refresh_token',
            'refresh_token': refresh_token,
            'client_id': CLIENT_ID,
            'client_secret': CLIENT_SECRET
        }

        response = requests.post(token_url, data=token_data)
        response.raise_for_status()
        new_tokens = response.json()

        new_access_token = new_tokens['access_token']

        # Salva nuovo access token (mantieni refresh token)
        tokens['access_token'] = new_access_token
        with open(DROPBOX_REFRESH_FILE, 'w') as f:
            json.dump(tokens, f)

        rich_print_success("Token rinnovato automaticamente!")
        return new_access_token

    except Exception as e:
        rich_print_error(f"Errore refresh token: {e}")
        return None

def test_token_validity(token):
    """Test validità token Dropbox"""
    try:
        dbx = dropbox.Dropbox(token)
        dbx.users_get_current_account()
        return True
    except:
        return False

def load_dropbox_token():
    """Carica token con gestione automatica refresh se scaduto"""
    # Prova prima con refresh token (OAuth)
    if os.path.exists(DROPBOX_REFRESH_FILE):
        try:
            with open(DROPBOX_REFRESH_FILE, 'r') as f:
                tokens = json.load(f)

            access_token = tokens.get('access_token')

            # Testa se token è valido
            if access_token and test_token_validity(access_token):
                rich_print_success("Token OAuth caricato correttamente")
                return access_token
            else:
                # Token scaduto, prova refresh
                rich_print_warning("Token scaduto, rinnovo automatico...")
                new_token = refresh_dropbox_token()
                if new_token:
                    return new_token
        except Exception as e:
            rich_print_warning(f"Errore caricamento OAuth token: {e}")

    # Fallback: token semplice da file
    if os.path.exists(DROPBOX_TOKEN_FILE):
        try:
            with open(DROPBOX_TOKEN_FILE, 'r') as f:
                token = f.read().strip()
            if token and test_token_validity(token):
                rich_print_success("Token semplice caricato correttamente")
                return token
        except Exception as e:
            rich_print_warning(f"Errore caricamento token semplice: {e}")

    # Nessun token valido trovato
    rich_print_warning("Nessun token valido trovato")

    print("\nScegli modalità autenticazione:")
    print("1. OAuth con refresh token (RACCOMANDATO - non scade mai)")
    print("2. Token semplice (scade dopo poche ore)")

    choice = input("\nScelta (1/2): ").strip()

    if choice == "1":
        return setup_oauth_flow()
    else:
        # Usa il vecchio metodo
        return get_token_from_file()

def test_dropbox(dbx, folder_name="/DropboxLinks_Output"):
    """Test completo connessione Dropbox + creazione cartelle"""
    try:
        # Test 1: Verifica account
        account = dbx.users_get_current_account()
        rich_print_success(f"Connesso come: {account.name.display_name}")

        # Test 2: Verifica/crea cartella
        try:
            dbx.files_get_metadata(folder_name)
            rich_print_success(f"Cartella {folder_name} già esistente")
        except:
            dbx.files_create_folder_v2(folder_name)
            rich_print_success(f"Cartella {folder_name} creata")

        return True

    except dropbox.exceptions.AuthError:
        rich_print_error("Errore autenticazione - provo refresh token...")
        new_token = refresh_dropbox_token()
        if new_token:
            return test_dropbox(dropbox.Dropbox(new_token), folder_name)
        return False
    except Exception as e:
        rich_print_error(f"Errore test Dropbox: {e}")
        return False

def validate_token(token):
    # Token preso direttamente da Dropbox, sempre valido
    return True


def get_token_from_file():
    # Controlla se esiste il file con il token
    token_file = "nuovo_token.txt"
    if os.path.exists(token_file):
        try:
            with open(token_file, 'r', encoding='utf-8') as f:
                new_token = f.read().strip()
            
            if new_token and len(new_token) > 100:
                rich_print_success(f"Token trovato nel file ({len(new_token)} caratteri)")
                return new_token
            else:
                rich_print_error("Token nel file non valido o troppo corto.")
        except Exception as e:
            rich_print_error(f"Errore nella lettura del file: {e}")
    
    # Mostra l'alert solo se il token non è valido o il file non esiste
    print("\n\nPer utilizzare questo script è necessario un token Dropbox.")
    print("Per generare un nuovo token, vai a questo link:")
    url = "\nhttps://www.dropbox.com/developers/apps/info/wbb7p5q216js9d2"
    print(url)
    print()

    rich_print_warning("ATTENZIONE:")
    print("1. Crea un file chiamato 'nuovo_token.txt' in questa cartella")
    print("2. Incolla il token nel file e salvalo")
    print("3. Riavvia lo script")
    print()

    if not os.path.exists(token_file):
        rich_print_error("File 'nuovo_token.txt' non trovato.")
    print("📝 Ricorda: crea il file, incolla il token e riavvia lo script.")
    return None


def get_valid_token():
    return get_token_from_file()


def get_all_files(dbx, folder_path):
    result = dbx.files_list_folder(folder_path)
    entries = result.entries
    while result.has_more:
        result = dbx.files_list_folder_continue(result.cursor)
        entries.extend(result.entries)
    return [e for e in entries if isinstance(e, dropbox.files.FileMetadata)]


def get_or_create_link(dbx, file_metadata, max_retries=3):
    """Crea o recupera link condiviso con retry automatico e backoff exponenziale"""

    for attempt in range(max_retries):
        try:
            # 🔑 Creazione link basata su file ID (non sul path)
            shared_link_metadata = dbx.sharing_create_shared_link_with_settings(
                file_metadata.id
            )
            url = shared_link_metadata.url

        except dropbox.exceptions.ApiError as e:
            error = e.error

            # Link già esistente - recuperalo
            if hasattr(error, 'get_shared_link_already_exists'):
                try:
                    links_metadata = dbx.sharing_list_shared_links(path=file_metadata.id).links
                    if links_metadata:
                        url = links_metadata[0].url
                    else:
                        return None
                except Exception as list_error:
                    rich_print_warning(f"Errore recupero link esistente per {file_metadata.name}: {list_error}")
                    if attempt < max_retries - 1:
                        wait_time = 2 ** attempt  # Backoff: 1s, 2s, 4s
                        time.sleep(wait_time)
                        continue
                    return None

            # Rate limit - attendi e riprova
            elif 'rate_limit' in str(error).lower() or 'too_many_requests' in str(error).lower():
                if attempt < max_retries - 1:
                    wait_time = 2 ** (attempt + 2)  # Backoff maggiore: 4s, 8s, 16s
                    rich_print_warning(f"Rate limit raggiunto, attendo {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                else:
                    rich_print_error(f"Rate limit superato per {file_metadata.name}")
                    return None

            # Altri errori API
            else:
                rich_print_warning(f"Errore API per {file_metadata.name}: {error}")
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    time.sleep(wait_time)
                    continue
                return None

        except dropbox.exceptions.AuthError:
            # Token scaduto - prova refresh
            rich_print_warning("Token scaduto durante generazione link, rinnovo...")
            new_token = refresh_dropbox_token()
            if new_token:
                dbx._oauth2_access_token = new_token
                if attempt < max_retries - 1:
                    continue
            return None

        except Exception as e:
            rich_print_warning(f"Errore generico per {file_metadata.name}: {e}")
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                time.sleep(wait_time)
                continue
            return None

        # Modifica dl=0 → dl=1 per download diretto
        if url and url.endswith("dl=0"):
            url = url.replace("dl=0", "dl=1")

        return url

    # Max retry raggiunto
    rich_print_error(f"Impossibile generare link per {file_metadata.name} dopo {max_retries} tentativi")
    return None


def main():
    # Verifica e ottieni un token valido con OAuth/refresh automatico
    valid_token = load_dropbox_token()
    if not valid_token:
        rich_print_error("Impossibile ottenere un token valido")
        return

    dbx = dropbox.Dropbox(valid_token)

    # Test connessione Dropbox
    if not test_dropbox(dbx):
        rich_print_error("Test connessione Dropbox fallito")
        return

    try:
        result = dbx.files_list_folder("")
        folders = []
        for entry in result.entries:
            if isinstance(entry, dropbox.files.FolderMetadata):
                folders.append((entry.name, entry.path_lower))

        if not folders:
            rich_print_warning("Nessuna cartella trovata nella root di Dropbox.")
            return

        print()
        display_folders_table(folders)

    except Exception as e:
        rich_print_error(f"Errore durante il recupero delle cartelle: {e}")
        return

    try:
        choice = int(input("\nSeleziona il numero della cartella: ")) - 1
        if choice < 0 or choice >= len(folders):
            rich_print_error("Scelta non valida.")
            return
        selected_folder = folders[choice][1]
    except ValueError:
        rich_print_error("Input non valido.")
        return

    # Chiedi il nome del file di output
    print("\nInserisci il nome del file dove salvare i link (senza estensione):")
    print("L'estensione .txt verrà aggiunta automaticamente")
    filename = input("Nome file: ").strip()

    if not filename:
        rich_print_error("Nome file non valido.")
        return

    # Rimuovi l'estensione .txt se inserita dall'utente
    if filename.endswith(".txt"):
        filename = filename[:-4]

    output_file = f"{filename}.txt"

    files = get_all_files(dbx, selected_folder)
    if not files:
        rich_print_warning("Nessun file trovato nella cartella selezionata.")
        return

    # Inizializza statistiche
    stats = {
        'total_files': len(files),
        'success_count': 0,
        'failed_count': 0,
        'output_file': output_file,
        'failed_files': [],
        'start_time': datetime.now()
    }

    print(f"\n🔄 Generazione link per {len(files)} file...")

    with open(output_file, "w") as f:
        for file_metadata in files:
            url = get_or_create_link(dbx, file_metadata)
            if url:
                line = f"{url}\n"
                f.write(line)
                stats['success_count'] += 1
            else:
                stats['failed_count'] += 1
                stats['failed_files'].append(file_metadata.name)

    # Calcola tempo totale
    stats['elapsed_time'] = (datetime.now() - stats['start_time']).total_seconds()

    # Mostra report finale
    generate_final_report(stats)


if __name__ == "__main__":
    main()
