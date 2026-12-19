#!/usr/bin/env python3

"""
Program will read in a csv file that contains contributions, dividends, and fees
for an investment account.
The program will sum all values and print out a total value for each.
"""

import argparse
import csv
import os
from pathlib import Path
import re
import sys

# Define GLOBAL CONSTANTS
DISPLAY_HEADER = "="
DISPLAY_FOOTER = "-"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Summarize contributions, dividends, fees, and other transactions from a Fidelity CSV."
    )
    parser.add_argument(
        "-f",
        "--file",
        dest="filename",
        help="Path to the Fidelity transaction CSV file.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        u_history = get_filename(args.filename)
        compute_totals(u_history)
        get_daterange(u_history)
    except KeyboardInterrupt:
        print("\nUser terminate request received")
        sys.exit(0)


def get_filename(cli_file=None):
    """Resolve the CSV path from CLI input or interactive prompt and verify it exists."""
    if cli_file:
        u_history = cli_file.strip()
    else:
        if sys.stdin.isatty():
            os.system("clear")
        u_history = input("Enter the path and csv filename: ").strip()

    if not u_history:
        print("No filename provided.")
        print()
        sys.exit(1)

    csv_path = Path(u_history).expanduser()
    if not csv_path.is_file():
        print(f"File not found: {csv_path}")
        print()
        sys.exit(1)

    return str(csv_path)


def display_header():
    print(DISPLAY_HEADER * 50)
    print("Contributions, Dividends, Fees")
    print(DISPLAY_FOOTER * 50)


def compute_totals(u_history):
    display_header()  # Print the Header Information
    tot_div = 0.0
    tot_contr = 0.0
    tot_fees = 0.0

    # Misc. fee/transactions totals
    tot_credit = 0.0
    tot_loan = 0.0
    tot_loan_repay = 0.0
    tot_loan_ori = 0.0
    tot_loan_fee = 0.0
    tot_cmv = 0.0

    # Xfer between funds totals
    tot_xout = 0.0
    tot_xin = 0.0

    notFound = [""]
    with open(u_history, "r", newline="") as afile:
        row = csv.reader(afile, delimiter=",")
        for r in row:
            if not r:
                continue
            rowstring = str(r)
            if re.search(r"Dividend", rowstring, re.IGNORECASE):
                my_div = float(r[3].replace(",", ""))
                tot_div += my_div
            elif re.search("Contribution", rowstring, re.IGNORECASE):
                my_contr = float(r[3].replace(",", ""))
                tot_contr += my_contr
            elif re.search("ADMINISTRATIVE FEES", rowstring, re.IGNORECASE):
                my_fees = float(r[3].replace(",", ""))
                tot_fees += my_fees
            elif re.search("REVENUE CREDIT", rowstring, re.IGNORECASE):
                my_credit = float(r[3].replace(",", ""))
                tot_credit += my_credit
            elif re.search("Loan Repayments", rowstring, re.IGNORECASE):
                my_loan_repay = float(r[3].replace(",", ""))
                tot_loan_repay += my_loan_repay
            elif re.search("Loan Origination", rowstring, re.IGNORECASE):
                my_loan_ori = float(r[3].replace(",", ""))
                tot_loan_ori += my_loan_ori
            elif re.search("Loan Setup Fee", rowstring, re.IGNORECASE):
                my_loan_fee = float(r[3].replace(",", ""))
                tot_loan_fee += my_loan_fee
            elif re.search("Loan", rowstring, re.IGNORECASE):
                my_loan = float(r[3].replace(",", ""))
                tot_loan += my_loan
            elif re.search("Change in Market Value", rowstring, re.IGNORECASE):
                my_cmv = float(r[3].replace(",", ""))
                tot_cmv += my_cmv
            elif re.search("Exchange out", rowstring, re.IGNORECASE):
                my_xout = float(r[3].replace(",", ""))
                tot_xout += my_xout
            elif re.search("Exchange In", rowstring, re.IGNORECASE):
                my_xin = float(r[3].replace(",", ""))
                tot_xin += my_xin
            else:
                notFound.append(r)

    print()
    print("Total CONTRIBUTIONS:\t ${:,.2f}".format(tot_contr))
    print("Total Dividends:\t ${:,.2f}".format(tot_div))
    print("Total ADMIN FEES:\t ${:,.2f}".format(tot_fees))
    print()
    print(DISPLAY_FOOTER * 50)
    print("Misc. Transactions:")
    print("Total REVENUE CREDIT:  \t ${:,.2f}".format(tot_credit))
    print("Total Loan:            \t ${:,.2f}".format(tot_loan))
    print("Total Loan Repayments: \t ${:,.2f}".format(tot_loan_repay))
    print("Total Loan Origination:\t ${:,.2f}".format(tot_loan_ori))
    print("Total Loan Setup Fee:  \t ${:,.2f}".format(tot_loan_fee))
    print(DISPLAY_FOOTER * 50)
    print("Xfer Between Funds:")
    print("Totat Exchange out:\t ${:,.2f}".format(tot_xout))
    print("Totat Exchange In:\t ${:,.2f}".format(tot_xin))

    print("\nMarket Value Change Sold Securities:\t ${:,.2f}".format(tot_cmv))


def get_daterange(u_history):
    with open(u_history, "r") as afile:
        datelist = [row for row in afile if re.match(r"\d", row)]

        if not datelist:
            print("No valid dates found")
        else:
            my_begin = datelist.pop(0)
            csv_enddate = re.sub(r",.*$", "", my_begin).strip("\n")

            my_end = datelist.pop()
            csv_startdate = re.sub(r",.*$", "", my_end).rstrip()
            print("Start Date:\t{}".format(csv_startdate))
            print("End Date:\t{}".format(csv_enddate))


if __name__ == "__main__":
    main()