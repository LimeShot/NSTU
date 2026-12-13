TEXINPUTS := ../latex template//:

.PHONY: all ru en clean

all: ru en

ru:
	TEXINPUTS="$(TEXINPUTS)" latexmk -xelatex -interaction=nonstopmode -halt-on-error paper_ru.tex

en:
	TEXINPUTS="$(TEXINPUTS)" latexmk -pdf -interaction=nonstopmode -halt-on-error paper_en.tex

clean:
	TEXINPUTS="$(TEXINPUTS)" latexmk -C paper_ru.tex paper_en.tex
