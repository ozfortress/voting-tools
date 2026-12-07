import argparse
import json
import sys
from collections import Counter
from io import *

# Syntax
# python3 parse_votes_new.py -f votes.txt
# python3 parse_votes_new.py -f votes.txt -d

# -d just adds the score to the end of the vote, for debugging purposes.
# -n doesn't cap the number of winners to 3.
# -t fills 1st, 2nd and 3rd place, with tied entrants sharing a place.
# -fp breaks ties using first-preference (1st place vote) totals.
# -md bolds the first place winner(s) in Markdown.

# Votes are counted case-insensitively, so these remember how names were typed.
labels = {}  # divisions and categories
spellings = {}  # every spelling of each name voted for
team_names = {}  # how each team typed its own name


def main():
    # Team names can contain characters the Windows default encoding can't print
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", "-f", help="File to read votes from", required=True)
    parser.add_argument("--debug", "-d", help="Debug mode", action="store_true")
    parser.add_argument(
        "--nocap", "-n", help="Don't cap to 3 results", action="store_true"
    )
    parser.add_argument(
        "--ties",
        "-t",
        help="Fill 1st, 2nd and 3rd place, with tied entrants sharing a place",
        action="store_true",
    )
    parser.add_argument(
        "--firstpref",
        "-fp",
        help="Break ties using first-preference (1st place vote) totals",
        action="store_true",
    )
    parser.add_argument(
        "--markdown",
        "-md",
        help="Bold the first place winner(s) in Markdown",
        action="store_true",
    )
    args = parser.parse_args()
    global debug
    debug = args.debug
    global nocap
    nocap = args.nocap
    global smart_ties
    smart_ties = args.ties
    global firstpref
    firstpref = args.firstpref
    global markdown
    markdown = args.markdown
    # If the file doesnt exist, exit
    rawvotes = dict()
    try:
        with open(args.file, "r", encoding="utf-8-sig") as votes_file:
            rawvotes = parse_votes(votes_file)

        #   for k       , v      in sorted(rawvotes.items()):
        for index, (division, voting) in enumerate(sorted(rawvotes.items())):
            # Markdown needs a gap here, or the line above joins the next heading
            if markdown and index:
                print()
            produce_division_report(division, voting)

    except FileNotFoundError:
        print("File not found")
        exit(1)


def parse_votes(votes_file: TextIOWrapper):
    # Read the file by line
    lines = [vote_line.strip() for vote_line in votes_file.readlines()]
    #  if vote_line not in ['', '\n']]
    voting_divisions = {}
    i = 0
    current_division = ""
    for line in lines:
        i += 1
        if line == "":
            continue
        if line == "\n":
            continue
        # Process each line of the votes dump.
        separator = line.split(":", 1)
        try:
            label = separator[0].strip()
            question = label.lower()
            response = separator[1].strip()
        except IndexError:
            print(f"[[ERROR]]: Malformed line {i} : {line}")
            print(f"[[FATAL]]: Correct this error before continuing.")
            exit(1)

        if (
            question == "your team division"
            or question == "division (premier/high/intermediate/main/open)"
        ):
            current_division = response.lower()
            labels.setdefault(current_division, response)
        elif question == "your team name" or question == "team name":
            # End of previous teams votes. In the event of the first team, nothing preceeded this so nothing happened.
            team_names[response.lower()] = response
        else:
            # The response is a comma separated list of votes, in theory.
            # Assuming that the response has been pre-santized, we can split it by commas.
            names = [name.strip() for name in response.split(",")]
            for name in names:
                spellings.setdefault(name.lower(), Counter())[name] += 1
            response = [name.lower() for name in names]
            # warn if more than 3 votes are given.
            if len(response) > 3:
                print(f"[[WARNING]]: Too many votes given for line {i} : {line}")

            # Do we know of this division?
            if current_division not in voting_divisions:
                voting_divisions[current_division] = {}

            # What category is this vote for?
            labels.setdefault(question, label)
            if question not in voting_divisions[current_division]:
                voting_divisions[current_division][question] = []

            # Add the votes to the list of votes for this category.
            voting_divisions[current_division][question] += [response]

    return voting_divisions


def display_name(name, category):
    # A team's own spelling wins, otherwise the most common one in the votes
    if "team" in category and name in team_names:
        return team_names[name]
    return spellings[name].most_common(1)[0][0]


def produce_division_report(division, voting):
    print(labels.get(division, division))
    print("=" * len(division))

    # loop through categories
    for vote_category, ballots in sorted(voting.items()):
        # Voting works by scoring 3 points to the first vote, 2 to the second and 1 to the third.
        # These are then summed up to give a total score.
        scores = {}
        first_prefs = {}
        for ballot in ballots:
            for i, vote in enumerate(ballot):
                if vote not in scores:
                    scores[vote] = 0
                scores[vote] += 3 - min(
                    i, 3
                )  # 3, 2, 1, and then don't count anything after
                if i == 0:
                    first_prefs[vote] = first_prefs.get(vote, 0) + 1
        # Entrants with the same rank are tied
        def rank(w):
            return (scores[w], first_prefs.get(w, 0) if firstpref else 0)

        # sort the scores and get the top 3
        winners = sorted(scores, key=rank, reverse=True)
        top_rank = rank(winners[0])
        if smart_ties:
            # Take the three best ranks, so every place has a recipient even when
            # there are ties. Entrants with no points can't place.
            places = sorted({rank(w) for w in winners if scores[w] > 0}, reverse=True)
            winners = [w for w in winners if rank(w) in places[:3]]
        elif not nocap:
            winners = winners[:3]
        entries = []
        for winner in winners:
            entry = display_name(winner, vote_category)
            if markdown and rank(winner) == top_rank:
                entry = f"**{entry}**"
            if debug and firstpref:
                entry += f" ({scores[winner]}, {first_prefs.get(winner, 0)}fp)"
            elif debug:
                entry += f" ({scores[winner]})"
            entries.append(entry)
        print(f"{labels[vote_category]}: {', '.join(entries)}")


if __name__ == "__main__":
    main()
