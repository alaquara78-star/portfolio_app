# Portfolio Analyzer

Calculateur FIFO / CUMP pour portefeuilles multi-actifs, multi-devises, multi-pays.

## Lancement rapide

```bash
# 1. Installer les dépendances
pip install -r requirements.txt

# 2. Générer des fichiers d'exemple (optionnel)
python sample_data/generate_samples.py

# 3. Lancer l'application
streamlit run app.py
```

L'application s'ouvre dans votre navigateur sur http://localhost:8501

## Format du fichier Excel

| Colonne | Obligatoire | Exemple |
|---------|-------------|---------|
| Date | Oui | 01/01/2024 |
| Ticker | Oui | AAPL |
| Type | Oui | Achat / Vente |
| Quantite | Oui | 100 |
| Prix | Oui | 185.50 |
| Devise | Non | USD |
| Pays | Non | USA |
| Entreprise | Non | Apple Inc. |

Les noms de colonnes sont détectés automatiquement (français, anglais, variantes).

## Lancer les tests

```bash
python -m pytest tests/ -v
```
