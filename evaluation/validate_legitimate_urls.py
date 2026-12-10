import csv
import socket
import ssl
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

# File locations
ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = ROOT / "evaluation" / "candidate_review.csv"
OUTPUT_FILE = ROOT / "evaluation" / "screening_results.csv"


def check_domain(row):
    """Collect preliminary DNS and HTTPS certificate evidence."""

    domain = row["domain"].strip()

    result = dict(row)

    result["dns_status"] = "not_checked"
    result["https_certificate"] = "not_checked"
    result["screening_result"] = "manual_review_required"

    # Check DNS resolution
    try:
        socket.getaddrinfo(domain, 443)
        result["dns_status"] = "resolved"

    except Exception as e:
        result["dns_status"] = "failed"
        result["https_certificate"] = "not_checked"
        result["screening_notes"] = str(e)[:200]
        return result

    # Check HTTPS certificate validity
    try:
        context = ssl.create_default_context()

        with socket.create_connection(
            (domain, 443), timeout=5
        ) as sock:

            with context.wrap_socket(
                sock, server_hostname=domain
            ) as secure_sock:

                secure_sock.getpeercert()

        result["https_certificate"] = "valid"

    except Exception as e:
        result["https_certificate"] = "failed"
        result["screening_notes"] = str(e)[:200]

    # Do not automatically approve any domain
    result["screening_result"] = "manual_review_required"

    return result


def main():

    with open(INPUT_FILE, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        original_columns = reader.fieldnames or []

    print(f"Loaded {len(rows)} candidate URLs.")
    print("Starting preliminary screening...\n")

    results = [None] * len(rows)

    with ThreadPoolExecutor(max_workers=8) as executor:

        futures = {
            executor.submit(check_domain, row): index
            for index, row in enumerate(rows)
        }

        for future in as_completed(futures):

            index = futures[future]

            try:
                result = future.result()
            except Exception as e:
                result = dict(rows[index])
                result["dns_status"] = "error"
                result["https_certificate"] = "error"
                result["screening_result"] = "manual_review_required"
                result["screening_notes"] = str(e)[:200]

            results[index] = result

            print(
                f"{index + 1}: {result['domain']} | "
                f"DNS: {result['dns_status']} | "
                f"HTTPS: {result['https_certificate']}"
            )

    extra_columns = [
        "dns_status",
        "https_certificate",
        "screening_result",
        "screening_notes"
    ]

    fieldnames = original_columns + [
        col for col in extra_columns
        if col not in original_columns
    ]

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8"
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames,
            extrasaction="ignore"
        )

        writer.writeheader()
        writer.writerows(results)

    print("\nSCREENING COMPLETED")
    print(f"Total URLs screened: {len(results)}")
    print(f"Results saved to: {OUTPUT_FILE}")
    print("All URLs still require legitimacy verification.")


if __name__ == "__main__":
    main()