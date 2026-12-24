# Πάμε Κουβά AI

Στατιστικές προτάσεις ποδοσφαίρου με επαληθευμένο ρεκόρ. Site: https://jimtsa80.github.io/football-picks/

Το περιεχόμενο παράγεται αυτόματα (GitHub Actions) και δημοσιεύεται πριν τη σέντρα· η ώρα του commit είναι η απόδειξη. `content/posts/` = ό,τι δημοσιεύτηκε, `content/record.json` = αποτελέσματα. 18+ · Παίξε υπεύθυνα. Data: TipsAudit.

## Presentation polish

Μετά από publish του HTML, το `scripts/polish_site.py` εφαρμόζει μόνο παρουσίαση (ετικέτες, άδειες ενότητες, κόμμα δεκαδικών, UX στο Ρεκόρ) χωρίς να αλλάζει picks/αποδόσεις/αποτελέσματα στα JSON:

```bash
python3 scripts/polish_site.py
```
