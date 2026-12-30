# make         build main.pdf, with the appendix after the references (needs latexmk and a TeX distribution with elsarticle)
# make tables  regenerate tables/ from results/
# make figures redraw figures/ from results/ (diagrams need TikZ)
# make check   numbers against their sources, citations, abstract and highlight limits
# make package flat copy for the journal in submission/
.PHONY: all tables figures check package clean
LATEXMK = latexmk -pdf -interaction=nonstopmode -halt-on-error
all:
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
	latexmk -C main.tex
