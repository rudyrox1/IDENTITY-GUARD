"""Build driver: assembles slides_a + slides_b into Identity_Guard_Presentation.pptx"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from deck_lib import new_pres
import slides_a
import slides_b

OUT = os.path.normpath(os.path.join(HERE, "..", "Identity_Guard_Presentation.pptx"))


def main():
    prs = new_pres()
    slides_a.build(prs)
    slides_b.build(prs)
    prs.save(OUT)
    print(f"OK: {len(prs.slides)} slides -> {OUT}")


if __name__ == "__main__":
    main()
