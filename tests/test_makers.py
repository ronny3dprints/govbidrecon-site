import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from fetch_contracts import makers
from fetch_makers import neat, site

T = "Deliver To: By: 0151 DAYS ADO Approved source is {} The solicitation is an RFQ and will be available."
assert makers(T.format("00736 203539-826.")) == [["00736", "203539-826"]]
assert makers(T.format("D0356 6.391-449.0.")) == [["D0356", "6.391-449.0"]]
assert makers("Approved sources are 31795 05146035-4-5501; 3R4K5 HRL1234WF2FR.") == [["31795", "05146035-4-5501"], ["3R4K5", "HRL1234WF2FR"]]
assert makers("No approved list here.") == [] and makers(None) == []
assert neat("EATON AEROQUIP LLC") == "Eaton Aeroquip LLC" and neat("Already Fine") == "Already Fine"
assert neat("JLG INDUSTRIES, INC.") == "JLG Industries, Inc."
assert neat("CO") == "Co" and neat("FALLS CITY OF OH INC.") == "Falls City of OH Inc."
assert site("www.jlg.com") == "https://www.jlg.com" and site("javascript:alert(1)") == "" and site(None) == ""
print("makers ok")
