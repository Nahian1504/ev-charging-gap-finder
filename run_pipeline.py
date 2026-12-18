import argparse
import sys
from datetime import date

from ev_gap import config
from ev_gap.clean import build_zip_table, clean_evs, clean_stations, read_centroids
from ev_gap.database import build_database, read_views
from ev_gap.download import download_all
from ev_gap.excel_model import write_workbook
from ev_gap.export import draw_preview, replace_block, results_markdown, write_tableau


def run(sample: bool = False, force: bool = False, output_dir=None) -> dict:
    source = config.SAMPLE_DIR if sample else config.RAW_DIR
    output = output_dir or (config.OUTPUT_DIR / "sample" if sample else config.OUTPUT_DIR)
    params = dict(config.SQL_PARAMS)
    if sample:
        params["min_evs"] = config.SAMPLE_MIN_EVS
    else:
        print("1/5 Downloading data")
        download_all(force=force)

    print("2/5 Cleaning with pandas")
    evs, ev_log = clean_evs(source / config.EV_FILE)
    stations, station_log = clean_stations(source / config.STATION_FILE)
    zips = build_zip_table(evs, stations, read_centroids(source / config.ZIP_FILE))
    for name, count in {**ev_log, **station_log}.items():
        print(f"  {name}: {count:,}")

    print("3/5 Building the SQL database")
    con = build_database(output / "ev_charging.db", evs, stations, zips, params)
    try:
        views = read_views(con)
    finally:
        con.close()
    if views["priority"].empty:
        raise ValueError("No ZIP passed the filters. Try a lower min_evs in ev_gap/config.py.")

    print("4/5 Writing Excel and Tableau files")
    label = "SAMPLE DATA: " if sample else ""
    note = "Sample data, not real results." if sample else f"Data downloaded by {date.today()}."
    write_workbook(output / "charging_revenue_model.xlsx", views["priority"], views["zips"], note)
    write_tableau(output / "tableau", views)

    print("5/5 Drawing the preview")
    if sample:
        draw_preview(output / "gap_preview.png", views["zips"], views["priority"], label)
    else:
        preview = config.ASSETS_DIR / "gap_preview.png"
        draw_preview(preview, views["zips"], views["priority"])
        readme = config.ROOT / "README.md"
        text = readme.read_text(encoding="utf-8")
        text = replace_block(text, "results", results_markdown(views))
        readme.write_text(text, encoding="utf-8")
        print("  README results updated")

    print(f"\nDone. Files are in {output}\n")
    cols = ["priority_rank", "zip", "county", "ev_count", "total_ports", "evs_per_port", "port_gap"]
    print(views["priority"][cols].head(config.TOP_N).round(1).to_string(index=False))
    return views


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="EV charging gap pipeline")
    parser.add_argument("--sample", action="store_true", help="use the made-up sample data")
    parser.add_argument("--force", action="store_true", help="download the data again")
    args = parser.parse_args()
    try:
        run(sample=args.sample, force=args.force)
    except (RuntimeError, ValueError, FileNotFoundError) as error:
        sys.exit(f"\nStopped: {error}")
