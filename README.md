# STRATIUM

An explainable five-factor decision system for historical NSE equity simulations. This repository currently contains the specification, exploratory studies, learning materials and interactive interface prototypes. The production engine is planned work.

## Start here

The 27 implementation tickets have been published since the v1.1 planning snapshot. GitHub tracks their current status.

- [Milestone index and blocking relationships](TICKET-REVIEW.md) · [Individual ticket files](docs/tickets/)
- Start with [GitHub issue #3](https://github.com/VishaaliS/STRATIUM/issues/3) to trace a simulated trade.

- [Product specification](SPEC.md) and [parent issue](https://github.com/VishaaliS/STRATIUM/issues/1)
- [Innovation backlog](INNOVATIONS.md) and [research notes](TRADER-RESEARCH.md)
- [Exploratory findings](trajectory/README.md), [lead–lag](trajectory/leadlag/README.md), [switching](trajectory/switching/README.md) and [stress tests](trajectory/stress/README.md)

## Preview locally

After cloning, open [portfolio.html](portfolio.html) or [dashboard-exploration.html](dashboard-exploration.html) in a browser. Compare the [five visual studies](mockups/index.html) and try the [trading walkthrough](lessons/0001-trade.html). Interface figures are fictional. Historical study results are exploratory.

## Data and scope

No live execution or brokerage integration. Raw price caches, constituent lists, generated CSVs and the organizer’s brief are excluded. The study notes describe source dates, methods and limitations. Supply permitted local data before running experiments. For the trajectory study, obtain the dated constituent list cited in its notes as `trajectory/members.csv` and run acquisition from the study directory. The independent sensitivity probe accepts an authorized price CSV as its command-line argument. The local brief links in the teaching materials require your own copy of the challenge document at the repository root.
