"""Build Identity_Guard_Azure_Deployment.pptx (10 slides, see azure_presentation.txt)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from deck_lib import new_pres
import azure_slides

prs = new_pres()
azure_slides.build(prs)

OUT = os.path.normpath(os.path.join(HERE, "..", "Identity_Guard_Azure_Deployment.pptx"))
prs.save(OUT)
print(f"saved {OUT} ({len(prs.slides)} slides)")
