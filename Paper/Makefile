# make         build main.pdf and appendix.pdf (needs latexmk and a TeX distribution with elsarticle)
# make tables  regenerate tables/ from results/
# make figures redraw figures/ from results/ (diagrams need TikZ)
# make check   numbers against their sources, citations, abstract and highlight limits
# make package flat copy for the journal in submission/
.PHONY: all tables figures check package clean
LATEXMK = latexmk -pdf -interaction=nonstopmode -halt-on-error
# Each document takes the numbers of the other's labels from its .aux (package xr-hyper),
# so they are compiled in turn; the second round only reruns what changed.
all:
	$(LATEXMK) appendix.tex
	$(LATEXMK) main.tex
	$(LATEXMK) appendix.tex
	$(LATEXMK) main.tex
tables:
	cd .. && python3 Paper/scripts/make_tables.py
figures:
	cd .. && python3 Paper/scripts/make_figures.py
check:
	python3 scripts/check_numbers.py && python3 scripts/check_paper.py
package: all
	python3 scripts/package.py
clean:
	latexmk -C main.tex appendix.tex
