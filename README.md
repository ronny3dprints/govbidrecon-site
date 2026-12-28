# GovBidRecon site

The GovBidRecon web page and the nightly list of open federal contracts, made from SAM.gov's public data file.
GovBidRecon is run by Iron Vanguard Group LLC and is not a government service.

- `scripts/fetch_contracts.py` makes `data/contracts.json`
- `.github/workflows/nightly.yml` runs it every night
