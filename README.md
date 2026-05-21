# Metricool - LinkGenerator

Automated Dropbox shared link generator for Metricool social media scheduling workflow.

## Overview

This tool generates shareable Dropbox links from video folders and exports them for use with Metricool's social media scheduling platform.

## Workflow

```
Dropbox Videos → LinkGenerator → Excel CSV → Metricool → Social Media
```

## Features

- **Multi-token OAuth2 system** - Manage multiple Dropbox apps
- **Parallel processing** - 5 concurrent workers for fast link generation
- **Rate limiting** - Intelligent 8 req/s throttling with adaptive backoff
- **Alphabetical sorting** - Both folders and files sorted automatically
- **Recursive scanning** - Optional subfolder support
- **Rich CLI interface** - Beautiful progress bars and status displays

## Installation

1. Create a virtual environment (recommended):
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

## Configuration

The script uses OAuth2 tokens stored in `dropbox_apps.json`. Make sure this file exists with your Dropbox app credentials.

## Usage

Run the script:
```bash
python3 LinkGeneratorDropbox.py
```

The script will:
1. Display available folders in your Dropbox
2. Let you select folders to process
3. Generate shared links for all files
4. Export links to a text file (alphabetically sorted)

## Output

Generated links are saved to:
- Current directory, OR
- `output/` directory, OR
- Custom path you specify

Files are named: `dropbox_links_YYYYMMDD_HHMMSS.txt`

## Excel Integration

The generated link files are designed to be imported into Excel files for Metricool:
- Metricool - PlanetSnaps.xlsx
- Metricool - DISC.xlsx
- Metricool - Clipcrushing (IG, TT, YT).xlsx
- Metricool - WaifuLullabies (IG, TT, PIN).xlsx

## Technical Details

- **Rate Limiting**: 8 requests/second (default)
- **Retry Logic**: Up to 3 retries with exponential backoff
- **Token Refresh**: Automatic OAuth2 token renewal
- **Performance**: Parallel processing with ThreadPoolExecutor (5 workers)

## Requirements

- Python 3.7+
- Dropbox app credentials (Client ID, Client Secret)
- OAuth2 access tokens

## Project Structure

```
Metricool - LinkGenerator/
├── LinkGeneratorDropbox.py    # Main script
├── dropbox_apps.json          # OAuth tokens (keep private)
├── requirements.txt           # Python dependencies
├── CLAUDE.md                  # Development log
└── README.md                  # This file
```

## Notes

- Links are generated with alphabetical sorting (folders first, then files)
- The script handles rate limiting automatically
- All operations are read-only (no file modifications)

## Troubleshooting

**Rate limit errors:**
- The script automatically backs off when rate limited
- Default rate: 8 req/s

**Token errors:**
- Check that `dropbox_apps.json` contains valid tokens
- Tokens are automatically refreshed when expired

**No files found:**
- Verify folder path in Dropbox
- Check that files exist in selected folders

## Development

See [CLAUDE.md](CLAUDE.md) for detailed development history and technical notes.

---

**Last Updated:** 2025-11-08
