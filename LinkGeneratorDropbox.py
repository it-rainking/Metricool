import sys
import subprocess
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict
from contextlib import contextmanager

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
    from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn, MofNCompleteColumn, TimeRemainingColumn
    console = Console()
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False
    print("💡 Suggerimento: installa 'rich' per output colorato (pip install rich)")

# --------------------------
# Configurazione rate limiting
# --------------------------
class RateLimiter:
    """Gestione intelligente dei rate limits di Dropbox"""
    def __init__(self, max_requests_per_second=8):
        self.max_requests_per_second = max_requests_per_second
        self.min_interval = 1.0 / max_requests_per_second
        self.last_request_time = 0
        self.lock = threading.Lock()
        self.consecutive_errors = 0
        self.current_wait_time = self.min_interval

    def wait_if_needed(self):
        """Attende se necessario per rispettare i rate limits"""
        with self.lock:
            current_time = time.time()
            time_since_last = current_time - self.last_request_time

            if time_since_last < self.current_wait_time:
                sleep_time = self.current_wait_time - time_since_last
                time.sleep(sleep_time)

            self.last_request_time = time.time()

    def register_success(self):
        """Registra una richiesta riuscita - può aumentare la velocità"""
        with self.lock:
            self.consecutive_errors = 0
            # Gradualmente riduci il wait time verso il minimo
            self.current_wait_time = max(self.min_interval, self.current_wait_time * 0.95)

    def register_rate_limit_error(self):
        """Registra un errore di rate limit - rallenta le richieste"""
        with self.lock:
            self.consecutive_errors += 1
            # Aumenta il wait time esponenzialmente
            self.current_wait_time = min(5.0, self.current_wait_time * 1.5)
            if RICH_AVAILABLE:
                console.print(f"⚠️ [yellow]Rate limit rilevato. Rallentamento a {self.current_wait_time:.2f}s tra richieste[/yellow]")
            else:
                print(f"⚠️ Rate limit rilevato. Rallentamento a {self.current_wait_time:.2f}s tra richieste")

# Istanza globale del rate limiter
rate_limiter = RateLimiter()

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

def format_bytes(bytes_size):
    """Formatta dimensione in bytes in formato leggibile"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_size < 1024.0:
            return f"{bytes_size:.2f} {unit}"
        bytes_size /= 1024.0
    return f"{bytes_size:.2f} PB"

def generate_detailed_statistics(stats):
    """Genera statistiche dettagliate con distribuzione per tipo file"""
    total_files = stats['total_files']
    success_count = stats['success_count']
    failed_count = stats['failed_count']
    output_file = stats['output_file']
    elapsed_time = stats['elapsed_time']
    failed_files = stats.get('failed_files', [])
    file_types = stats.get('file_types', {})
    total_size = stats.get('total_size', 0)
    largest_file = stats.get('largest_file', None)
    smallest_file = stats.get('smallest_file', None)
    avg_time_per_file = elapsed_time / total_files if total_files > 0 else 0

    success_rate = (success_count / total_files * 100) if total_files > 0 else 0

    print("\n" + "="*70)
    if RICH_AVAILABLE:
        console.print("[bold cyan]📊 REPORT FINALE - STATISTICHE DETTAGLIATE[/bold cyan]")
    else:
        print("📊 REPORT FINALE - STATISTICHE DETTAGLIATE")
    print("="*70)

    # Statistiche generali
    print(f"\n📁 [bold]File processati totali:[/bold] {total_files}" if RICH_AVAILABLE else f"\n📁 File processati totali: {total_files}")

    if success_count > 0:
        rich_print_success(f"Link generati: {success_count}/{total_files} ({success_rate:.1f}%)")

    if failed_count > 0:
        rich_print_error(f"Link falliti: {failed_count}")
        if failed_files:
            print("\n   File con errori:")
            for filename in failed_files[:10]:
                print(f"   • {filename}")
            if len(failed_files) > 10:
                print(f"   ... e altri {len(failed_files) - 10} file")

    # Distribuzione per tipo file
    if file_types:
        print("\n📂 Distribuzione per tipo di file:")
        if RICH_AVAILABLE:
            from rich.table import Table
            table = Table(show_header=True, header_style="bold cyan")
            table.add_column("Estensione", justify="left", style="green")
            table.add_column("Conteggio", justify="right", style="yellow")
            table.add_column("Percentuale", justify="right", style="blue")

            sorted_types = sorted(file_types.items(), key=lambda x: x[1], reverse=True)
            for ext, count in sorted_types[:10]:  # Top 10
                percentage = (count / total_files * 100)
                table.add_row(ext if ext else "Senza estensione", str(count), f"{percentage:.1f}%")

            console.print(table)
        else:
            sorted_types = sorted(file_types.items(), key=lambda x: x[1], reverse=True)
            for ext, count in sorted_types[:10]:
                percentage = (count / total_files * 100)
                print(f"   {ext if ext else 'Senza estensione'}: {count} ({percentage:.1f}%)")

    # Dimensioni
    if total_size > 0:
        print(f"\n💾 Dimensione totale: {format_bytes(total_size)}")
        if largest_file:
            print(f"   📈 File più grande: {largest_file[0]} ({format_bytes(largest_file[1])})")
        if smallest_file:
            print(f"   📉 File più piccolo: {smallest_file[0]} ({format_bytes(smallest_file[1])})")

    # Performance
    hours, remainder = divmod(int(elapsed_time), 3600)
    minutes, seconds = divmod(remainder, 60)
    time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}" if hours > 0 else f"{minutes:02d}:{seconds:02d}"
    print(f"\n⏱  Tempo totale: {time_str}")
    print(f"   ⚡ Tempo medio per file: {avg_time_per_file:.2f}s")
    if success_count > 0:
        print(f"   🚀 Velocità: {success_count / elapsed_time:.1f} link/secondo")

    # File output con path completo
    if success_count > 0:
        if RICH_AVAILABLE:
            console.print(f"\n✅ [green]File salvato:[/green] [bold cyan]{output_file}[/bold cyan]")
        else:
            print(f"\n✅ File salvato: {output_file}")

    print("="*70 + "\n")

def display_folders_table(folders):
    """Visualizza cartelle in una tabella Rich formattata"""
    if not RICH_AVAILABLE:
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

# Configurazione OAuth Dropbox - Sistema Multi-Token
MULTI_TOKEN_FILE = "dropbox_apps.json"
# Credenziali app Full Dropbox (accesso a tutte le cartelle)
CLIENT_ID = "wqb8bz2pu09hv4b"
CLIENT_SECRET = "lvbsv7ochk0yp7o"
REDIRECT_URI = "http://localhost"

# File legacy per compatibilità
DROPBOX_TOKEN_FILE = "TOKEN_DROPBOX.txt"
DROPBOX_REFRESH_FILE = "dropbox_tokens.txt"

# --------------------------
# SISTEMA MULTI-TOKEN DROPBOX
# --------------------------
def load_multi_token_config():
    """Carica configurazione multi-token dal file JSON"""
    if os.path.exists(MULTI_TOKEN_FILE):
        try:
            with open(MULTI_TOKEN_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            rich_print_warning(f"Errore caricamento config multi-token: {e}")
    return {"apps": []}

def save_multi_token_config(config):
    """Salva configurazione multi-token nel file JSON"""
    try:
        with open(MULTI_TOKEN_FILE, 'w') as f:
            json.dump(config, f, indent=2)
        return True
    except Exception as e:
        rich_print_error(f"Errore salvataggio config: {e}")
        return False

def display_dropbox_apps(apps):
    """Visualizza le app Dropbox configurate in una tabella"""
    if not apps:
        rich_print_warning("Nessuna app Dropbox configurata")
        return

    if RICH_AVAILABLE:
        from rich.table import Table
        table = Table(title="[bold cyan]🔑 App Dropbox Configurate[/bold cyan]", show_header=True, header_style="bold white")
        table.add_column("#", justify="center", style="bold cyan", width=4)
        table.add_column("Nome App", justify="left", style="green", min_width=20)
        table.add_column("Utente", justify="left", style="yellow", min_width=20)
        table.add_column("Tipo", justify="center", style="blue", width=10)
        table.add_column("Stato", justify="center", style="magenta", width=10)

        for i, app in enumerate(apps, 1):
            status = "✅ OK" if app.get('valid', False) else "❌ Invalido"
            table.add_row(
                str(i),
                app.get('name', 'N/A'),
                app.get('user', 'N/A'),
                app.get('type', 'OAuth'),
                status
            )

        console.print(table)
    else:
        print("\n🔑 App Dropbox Configurate:")
        for i, app in enumerate(apps, 1):
            status = "✅ OK" if app.get('valid', False) else "❌ Invalido"
            print(f"{i}. {app.get('name', 'N/A')} - {app.get('user', 'N/A')} [{status}]")

def get_dropbox_user_info(token):
    """Ottiene informazioni sull'utente Dropbox"""
    try:
        dbx = dropbox.Dropbox(token)
        account = dbx.users_get_current_account()
        return {
            'name': account.name.display_name,
            'email': account.email
        }
    except:
        return None

def add_new_dropbox_app():
    """Aggiunge una nuova app Dropbox alla configurazione"""
    print("\n" + "="*60)
    if RICH_AVAILABLE:
        console.print("[bold cyan]➕ Aggiungi nuova App Dropbox[/bold cyan]")
    else:
        print("➕ Aggiungi nuova App Dropbox")
    print("="*60)

    app_name = input("\nInserisci un nome per questa app (es. 'ClipCrushing', 'IgniteDaily'): ").strip()
    if not app_name:
        rich_print_error("Nome app non valido")
        return None

    print("\nTipo di autenticazione:")
    print("1. OAuth con refresh token (RACCOMANDATO)")
    print("2. Token semplice")

    auth_choice = input("\nScelta (1/2): ").strip()

    if auth_choice == "1":
        token = setup_oauth_flow_for_app(app_name)
        token_type = "oauth"
    else:
        token = get_token_from_user(app_name)
        token_type = "simple"

    if not token:
        return None

    # Ottieni info utente
    user_info = get_dropbox_user_info(token)
    if not user_info:
        rich_print_error("Token non valido o problema di connessione")
        return None

    app_config = {
        'name': app_name,
        'type': token_type,
        'access_token': token,
        'user': user_info['name'],
        'email': user_info['email'],
        'valid': True,
        'added_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }

    if token_type == "oauth":
        # Salva anche il refresh token se OAuth
        try:
            with open(DROPBOX_REFRESH_FILE, 'r') as f:
                tokens = json.load(f)
                if 'refresh_token' in tokens:
                    app_config['refresh_token'] = tokens['refresh_token']
        except:
            pass

    rich_print_success(f"App '{app_name}' aggiunta con successo!")
    return app_config

def setup_oauth_flow_for_app(app_name):
    """Setup OAuth2 per una specifica app"""
    import requests

    rich_print_warning(f"Configurazione OAuth per '{app_name}'")

    auth_params = {
        'client_id': CLIENT_ID,
        'response_type': 'code',
        'redirect_uri': REDIRECT_URI,
        'token_access_type': 'offline'
    }
    auth_url = f"https://www.dropbox.com/oauth2/authorize?{urlencode(auth_params)}"

    print("\n1. Apri questo URL nel browser (si aprirà automaticamente):")
    print(f"   {auth_url}\n")

    webbrowser.open(auth_url)

    print("2. Autorizza l'applicazione")
    print("3. Copia il codice dalla URL finale (dopo 'code=')\n")

    auth_code = input("Incolla il codice qui: ").strip()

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

        access_token = tokens['access_token']
        refresh_token = tokens['refresh_token']

        # Salva temporaneamente per compatibilità
        with open(DROPBOX_REFRESH_FILE, 'w') as f:
            json.dump({
                'access_token': access_token,
                'refresh_token': refresh_token
            }, f)

        return access_token

    except Exception as e:
        rich_print_error(f"Errore durante OAuth flow: {e}")
        return None

def get_token_from_user(app_name):
    """Richiede token manuale all'utente"""
    print(f"\nInserisci il token per l'app '{app_name}'")
    print("Per generare un token, vai su: https://www.dropbox.com/developers/apps")
    token = input("\nToken: ").strip()

    if token and len(token) > 50:
        return token
    else:
        rich_print_error("Token non valido")
        return None

def select_dropbox_app():
    """Permette di selezionare quale app Dropbox usare"""
    config = load_multi_token_config()
    apps = config.get('apps', [])

    # Valida i token esistenti
    for app in apps:
        app['valid'] = test_token_validity(app.get('access_token', ''))

    while True:
        print("\n" + "="*60)
        if RICH_AVAILABLE:
            console.print("[bold cyan]🔑 Gestione App Dropbox[/bold cyan]")
        else:
            print("🔑 Gestione App Dropbox")
        print("="*60)

        if apps:
            display_dropbox_apps(apps)
            print(f"\n{len(apps)+1}. ➕ Aggiungi nuova app")
            print(f"{len(apps)+2}. ❌ Rimuovi app")
            print("0. 🔄 Aggiorna/Refresh token")
        else:
            print("\n⚠️  Nessuna app Dropbox configurata")
            print("\n1. ➕ Aggiungi nuova app")

        try:
            if apps:
                choice = input(f"\nSeleziona app (1-{len(apps)+2}): ").strip()
            else:
                choice = input("\nSelezione: ").strip()

            if choice == "0" and apps:
                # Refresh token
                refresh_app_index = int(input(f"Quale app vuoi aggiornare? (1-{len(apps)}): ")) - 1
                if 0 <= refresh_app_index < len(apps):
                    app = apps[refresh_app_index]
                    if app.get('type') == 'oauth' and 'refresh_token' in app:
                        new_token = refresh_token_for_app(app)
                        if new_token:
                            apps[refresh_app_index]['access_token'] = new_token
                            apps[refresh_app_index]['valid'] = True
                            save_multi_token_config(config)
                            rich_print_success("Token aggiornato!")
                    else:
                        rich_print_warning("Questa app non supporta il refresh automatico")
                continue

            choice_num = int(choice)

            if choice_num == 0:
                continue
            elif 1 <= choice_num <= len(apps):
                # App selezionata
                selected_app = apps[choice_num - 1]
                if selected_app['valid']:
                    rich_print_success(f"App selezionata: {selected_app['name']}")
                    return selected_app['access_token'], selected_app['name']
                else:
                    rich_print_error("Token non valido. Aggiorna il token o rimuovi l'app.")
                    continue
            elif choice_num == len(apps) + 1:
                # Aggiungi nuova app
                new_app = add_new_dropbox_app()
                if new_app:
                    apps.append(new_app)
                    config['apps'] = apps
                    save_multi_token_config(config)
                    rich_print_success(f"Vuoi usare '{new_app['name']}' ora?")
                    use_now = input("(s/n): ").strip().lower()
                    if use_now in ['s', 'si', 'y', 'yes']:
                        return new_app['access_token'], new_app['name']
                continue
            elif choice_num == len(apps) + 2:
                # Rimuovi app
                remove_index = int(input(f"Quale app vuoi rimuovere? (1-{len(apps)}): ")) - 1
                if 0 <= remove_index < len(apps):
                    removed = apps.pop(remove_index)
                    config['apps'] = apps
                    save_multi_token_config(config)
                    rich_print_success(f"App '{removed['name']}' rimossa")
                continue
            else:
                rich_print_error("Scelta non valida")
                continue

        except ValueError:
            rich_print_error("Input non valido")
            continue
        except KeyboardInterrupt:
            print("\n\nOperazione annullata")
            return None, None

def refresh_token_for_app(app):
    """Rinnova token per una specifica app"""
    import requests

    try:
        refresh_token = app.get('refresh_token')
        if not refresh_token:
            return None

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

        return new_tokens['access_token']
    except Exception as e:
        rich_print_error(f"Errore refresh: {e}")
        return None

# --------------------------
# FUNZIONI LEGACY (per compatibilità)
# --------------------------
def setup_oauth_flow():
    """Setup completo OAuth2 con refresh token"""
    import requests

    rich_print_warning("Configurazione OAuth Dropbox con refresh token")

    auth_params = {
        'client_id': CLIENT_ID,
        'response_type': 'code',
        'redirect_uri': REDIRECT_URI,
        'token_access_type': 'offline'
    }
    auth_url = f"https://www.dropbox.com/oauth2/authorize?{urlencode(auth_params)}"

    print("\n1. Apri questo URL nel browser (si aprirà automaticamente):")
    print(f"   {auth_url}\n")

    webbrowser.open(auth_url)

    print("2. Autorizza l'applicazione")
    print("3. Copia il codice dalla URL finale (dopo 'code=')\n")

    auth_code = input("Incolla il codice qui: ").strip()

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
    if os.path.exists(DROPBOX_REFRESH_FILE):
        try:
            with open(DROPBOX_REFRESH_FILE, 'r') as f:
                tokens = json.load(f)

            access_token = tokens.get('access_token')

            if access_token and test_token_validity(access_token):
                rich_print_success("Token OAuth caricato correttamente")
                return access_token
            else:
                rich_print_warning("Token scaduto, rinnovo automatico...")
                new_token = refresh_dropbox_token()
                if new_token:
                    return new_token
        except Exception as e:
            rich_print_warning(f"Errore caricamento OAuth token: {e}")

    if os.path.exists(DROPBOX_TOKEN_FILE):
        try:
            with open(DROPBOX_TOKEN_FILE, 'r') as f:
                token = f.read().strip()
            if token and test_token_validity(token):
                rich_print_success("Token semplice caricato correttamente")
                return token
        except Exception as e:
            rich_print_warning(f"Errore caricamento token semplice: {e}")

    rich_print_warning("Nessun token valido trovato")

    print("\nScegli modalità autenticazione:")
    print("1. OAuth con refresh token (RACCOMANDATO - non scade mai)")
    print("2. Token semplice (scade dopo poche ore)")

    choice = input("\nScelta (1/2): ").strip()

    if choice == "1":
        return setup_oauth_flow()
    else:
        return get_token_from_file()

def test_dropbox(dbx, folder_name="/DropboxLinks_Output"):
    """Test completo connessione Dropbox + creazione cartelle"""
    try:
        account = dbx.users_get_current_account()
        rich_print_success(f"Connesso come: {account.name.display_name}")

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

def get_token_from_file():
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

def get_all_files_recursive(dbx, folder_path, include_subfolders=False):
    """Recupera tutti i file, opzionalmente includendo sottocartelle"""
    all_files = []

    def process_folder(path):
        try:
            result = dbx.files_list_folder(path)
            entries = result.entries

            while result.has_more:
                result = dbx.files_list_folder_continue(result.cursor)
                entries.extend(result.entries)

            for entry in entries:
                if isinstance(entry, dropbox.files.FileMetadata):
                    all_files.append(entry)
                elif isinstance(entry, dropbox.files.FolderMetadata) and include_subfolders:
                    process_folder(entry.path_lower)
        except Exception as e:
            rich_print_warning(f"Errore lettura cartella {path}: {e}")

    process_folder(folder_path)
    return all_files

def get_or_create_link(dbx, file_metadata, max_retries=3):
    """Crea o recupera link condiviso con retry automatico e gestione rate limiting"""

    for attempt in range(max_retries):
        # Rispetta il rate limiting
        rate_limiter.wait_if_needed()

        try:
            # Crea link condiviso - usando path invece di ID per evitare output verboso
            shared_link_metadata = dbx.sharing_create_shared_link_with_settings(
                path=file_metadata.path_display
            )
            # Estrai URL come stringa
            url = shared_link_metadata.url
            rate_limiter.register_success()

        except dropbox.exceptions.ApiError as e:
            error = e.error

            if hasattr(error, 'get_shared_link_already_exists'):
                try:
                    links_metadata = dbx.sharing_list_shared_links(path=file_metadata.path_display).links
                    if links_metadata:
                        url = links_metadata[0].url
                        rate_limiter.register_success()
                    else:
                        return None
                except Exception as list_error:
                    if attempt < max_retries - 1:
                        wait_time = 2 ** attempt
                        time.sleep(wait_time)
                        continue
                    return None

            elif 'rate_limit' in str(error).lower() or 'too_many_requests' in str(error).lower():
                rate_limiter.register_rate_limit_error()
                if attempt < max_retries - 1:
                    wait_time = 2 ** (attempt + 3)
                    time.sleep(wait_time)
                    continue
                else:
                    return None

            else:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    time.sleep(wait_time)
                    continue
                return None

        except dropbox.exceptions.AuthError:
            new_token = refresh_dropbox_token()
            if new_token:
                dbx._oauth2_access_token = new_token
                if attempt < max_retries - 1:
                    continue
            return None

        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                time.sleep(wait_time)
                continue
            return None

        if url and url.endswith("dl=0"):
            url = url.replace("dl=0", "dl=1")

        return url

    return None

def process_file_parallel(args):
    """Funzione worker per processing parallelo"""
    dbx, file_metadata = args
    try:
        url = get_or_create_link(dbx, file_metadata)
        return (file_metadata, url)
    except Exception as e:
        # Log errore per debugging
        if RICH_AVAILABLE:
            console.print(f"[red]Errore processing {file_metadata.name}: {e}[/red]")
        return (file_metadata, None)

def parse_folder_selection(selection_input, max_folders):
    """Parsing della selezione multipla (es: '1,3,5' o '1-5')"""
    selected = set()
    parts = selection_input.split(',')

    for part in parts:
        part = part.strip()
        if '-' in part:
            try:
                start, end = map(int, part.split('-'))
                selected.update(range(start, end + 1))
            except:
                continue
        else:
            try:
                selected.add(int(part))
            except:
                continue

    # Filtra solo numeri validi
    selected = {n for n in selected if 1 <= n <= max_folders}
    return sorted(list(selected))

def navigate_folders(dbx, current_path=""):
    """Naviga interattivamente tra le cartelle Dropbox"""
    selected_folders = []

    while True:
        try:
            # Mostra path corrente
            display_path = current_path if current_path else "/ (Root)"
            print("\n" + "="*60)
            if RICH_AVAILABLE:
                console.print(f"[bold cyan]📂 Posizione corrente:[/bold cyan] [yellow]{display_path}[/yellow]")
            else:
                print(f"📂 Posizione corrente: {display_path}")
            print("="*60)

            # Elenca cartelle
            result = dbx.files_list_folder(current_path)
            folders = []
            for entry in result.entries:
                if isinstance(entry, dropbox.files.FolderMetadata):
                    folders.append((entry.name, entry.path_lower))

            while result.has_more:
                result = dbx.files_list_folder_continue(result.cursor)
                for entry in result.entries:
                    if isinstance(entry, dropbox.files.FolderMetadata):
                        folders.append((entry.name, entry.path_lower))

            # Ordina cartelle alfabeticamente per nome
            folders.sort(key=lambda x: x[0].lower())

            if not folders:
                rich_print_warning("Nessuna sottocartella trovata.")
                if not current_path:
                    return None

                # Opzione per selezionare la cartella corrente
                use_current = input("\nUsare questa cartella? (s/n): ").strip().lower()
                if use_current in ['s', 'si', 'y', 'yes']:
                    return [(current_path.split('/')[-1], current_path)]
                else:
                    # Torna indietro
                    parent_path = '/'.join(current_path.split('/')[:-1])
                    current_path = parent_path
                    continue

            # Mostra tabella cartelle
            print()
            display_folders_table(folders)

            # Opzioni di navigazione
            print(f"\n📌 Opzioni:")
            print(f"   [1-{len(folders)}] Naviga nella cartella")
            print(f"   [s] Seleziona cartella(e) corrente(i) e continua")
            print(f"   [u] Usa questa cartella e procedi")
            if current_path:
                print(f"   [..] Torna indietro")
            print(f"   [q] Esci/Annulla")

            choice = input("\nScelta: ").strip().lower()

            if choice == 'q':
                return None
            elif choice == '..':
                if current_path:
                    parent_path = '/'.join(current_path.split('/')[:-1])
                    current_path = parent_path
                continue
            elif choice == 's':
                # Selezione multipla
                print("\n💡 Seleziona cartelle:")
                print("   - Singole: 1,3,5")
                print("   - Intervallo: 1-5")
                print("   - Combinato: 1,3,5-8")

                selection_input = input("\nSeleziona: ").strip()
                selected_indices = parse_folder_selection(selection_input, len(folders))

                if not selected_indices:
                    rich_print_error("Nessuna selezione valida")
                    continue

                selected = [folders[i-1] for i in selected_indices]
                selected_folders.extend(selected)

                print(f"\n✅ Aggiunte: {', '.join([name for name, _ in selected])}")
                print(f"📋 Totale selezionate: {len(selected_folders)}")

                continue_select = input("\nSelezionare altre cartelle? (s/n): ").strip().lower()
                if continue_select not in ['s', 'si', 'y', 'yes']:
                    return selected_folders
            elif choice == 'u':
                # Usa cartella corrente
                folder_name = current_path.split('/')[-1] if current_path else "Root"
                return [(folder_name, current_path)]
            else:
                # Naviga nella cartella selezionata
                try:
                    folder_index = int(choice) - 1
                    if 0 <= folder_index < len(folders):
                        current_path = folders[folder_index][1]
                    else:
                        rich_print_error("Numero non valido")
                except ValueError:
                    rich_print_error("Input non valido")

        except Exception as e:
            rich_print_error(f"Errore navigazione: {e}")
            return None

def main():
    # Sistema Multi-Token: seleziona quale app Dropbox usare
    valid_token, app_name = select_dropbox_app()
    if not valid_token:
        rich_print_error("Impossibile ottenere un token valido")
        return

    dbx = dropbox.Dropbox(valid_token)

    # Test connessione
    if RICH_AVAILABLE:
        console.print(f"\n[bold cyan]🔗 Connesso all'app:[/bold cyan] [green]{app_name}[/green]")
    else:
        print(f"\n🔗 Connesso all'app: {app_name}")

    if not test_dropbox(dbx):
        rich_print_error("Test connessione Dropbox fallito")
        return

    # Navigazione interattiva nelle cartelle
    print("\n" + "="*60)
    if RICH_AVAILABLE:
        console.print("[bold cyan]📂 Selezione Cartelle[/bold cyan]")
    else:
        print("📂 Selezione Cartelle")
    print("="*60)

    print("\nNaviga tra le cartelle per trovare quella che ti serve.")
    print("(Es. Apps → ClipCrushing → Archivio Fun Videos)\n")

    selected_folders = navigate_folders(dbx)

    if not selected_folders:
        rich_print_warning("Nessuna cartella selezionata. Operazione annullata.")
        return

    print(f"\n✅ Cartelle selezionate: {', '.join([name for name, _ in selected_folders])}")

    # Opzione ricerca ricorsiva
    include_subfolders = False
    recursive_input = input("\n🔍 Includere sottocartelle? (s/n): ").strip().lower()
    if recursive_input in ['s', 'si', 'y', 'yes']:
        include_subfolders = True
        rich_print_success("Ricerca ricorsiva attivata")

    # Nome file output e scelta cartella di destinazione
    print("\n📝 Dove vuoi salvare il file di output?")
    print("1. Nella cartella corrente (dove si trova lo script)")
    print("2. In una cartella 'output' (verrà creata se non esiste)")
    print("3. Percorso personalizzato")

    save_choice = input("\nScelta (1/2/3): ").strip()

    print("\nInserisci il nome del file dove salvare i link (senza estensione):")
    print("L'estensione .txt verrà aggiunta automaticamente")
    filename = input("Nome file: ").strip()

    if not filename:
        rich_print_error("Nome file non valido.")
        return

    if filename.endswith(".txt"):
        filename = filename[:-4]

    # Determina il percorso di output
    if save_choice == "2":
        output_dir = os.path.join(os.getcwd(), "output")
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            rich_print_success(f"Cartella 'output' creata")
        output_file = os.path.join(output_dir, f"{filename}.txt")
    elif save_choice == "3":
        custom_path = input("\nInserisci il percorso completo della cartella: ").strip()
        if not os.path.exists(custom_path):
            try:
                os.makedirs(custom_path)
                rich_print_success(f"Cartella creata: {custom_path}")
            except Exception as e:
                rich_print_error(f"Impossibile creare la cartella: {e}")
                return
        output_file = os.path.join(custom_path, f"{filename}.txt")
    else:
        output_file = os.path.join(os.getcwd(), f"{filename}.txt")

    # Mostra il path completo
    output_file = os.path.abspath(output_file)
    print(f"\n📁 Il file verrà salvato in:")
    if RICH_AVAILABLE:
        console.print(f"   [bold cyan]{output_file}[/bold cyan]")
    else:
        print(f"   {output_file}")

    # Raccolta file da tutte le cartelle selezionate
    print("\n📂 Raccolta file dalle cartelle selezionate...")
    all_files = []

    for folder_name, folder_path in selected_folders:
        print(f"   📁 Scansione: {folder_name}...")
        folder_files = get_all_files_recursive(dbx, folder_path, include_subfolders)
        all_files.extend(folder_files)
        print(f"      Trovati {len(folder_files)} file")

    if not all_files:
        rich_print_warning("Nessun file trovato nelle cartelle selezionate.")
        return

    print(f"\n✅ Totale file da processare: {len(all_files)}")

    # Inizializza statistiche dettagliate
    stats = {
        'total_files': len(all_files),
        'success_count': 0,
        'failed_count': 0,
        'output_file': output_file,
        'failed_files': [],
        'start_time': datetime.now(),
        'file_types': defaultdict(int),
        'total_size': 0,
        'largest_file': None,
        'smallest_file': None
    }

    # Calcola statistiche sui file
    for file_meta in all_files:
        ext = os.path.splitext(file_meta.name)[1].lower()
        stats['file_types'][ext if ext else 'no_extension'] += 1
        stats['total_size'] += file_meta.size

        if stats['largest_file'] is None or file_meta.size > stats['largest_file'][1]:
            stats['largest_file'] = (file_meta.name, file_meta.size)

        if stats['smallest_file'] is None or file_meta.size < stats['smallest_file'][1]:
            stats['smallest_file'] = (file_meta.name, file_meta.size)

    # Processing con progress bar e parallelizzazione
    max_workers = 5  # Numero thread paralleli

    # Lista per raccogliere tutti i risultati prima di scriverli
    all_results = []

    if RICH_AVAILABLE:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            MofNCompleteColumn(),
            TimeElapsedColumn(),
            TimeRemainingColumn()
        ) as progress:
            task = progress.add_task("🔄 Generazione link...", total=len(all_files))

            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {executor.submit(process_file_parallel, (dbx, file_meta)): file_meta
                          for file_meta in all_files}

                for future in as_completed(futures):
                    file_metadata, url = future.result()
                    if url:
                        # Raccoglie risultati con percorso completo per ordinamento successivo
                        all_results.append((file_metadata.path_display, file_metadata.name, url))
                        stats['success_count'] += 1
                    else:
                        stats['failed_count'] += 1
                        stats['failed_files'].append(file_metadata.name)

                    progress.update(task, advance=1)
    else:
        # Fallback senza progress bar
        print(f"\n🔄 Generazione link per {len(all_files)} file...")
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(process_file_parallel, (dbx, file_meta)): file_meta
                      for file_meta in all_files}

            completed = 0
            for future in as_completed(futures):
                file_metadata, url = future.result()
                if url:
                    # Raccoglie risultati con percorso completo per ordinamento successivo
                    all_results.append((file_metadata.path_display, file_metadata.name, url))
                    stats['success_count'] += 1
                else:
                    stats['failed_count'] += 1
                    stats['failed_files'].append(file_metadata.name)

                completed += 1
                if completed % 10 == 0:
                    print(f"   Processati: {completed}/{len(all_files)}")

    # Ordina risultati per cartella (path) e nome file
    all_results.sort(key=lambda x: (x[0].lower(), x[1].lower()))

    # Scrive tutti i link ordinati nel file
    with open(output_file, "w") as f:
        for _, _, url in all_results:
            f.write(f"{url}\n")

    # Calcola tempo totale
    stats['elapsed_time'] = (datetime.now() - stats['start_time']).total_seconds()

    # Mostra report dettagliato
    generate_detailed_statistics(stats)


if __name__ == "__main__":
    main()
