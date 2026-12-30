"""Sample pages laid out like Wikipedia's, with its figures as retrieved on 28 December 2026."""
R = """3|1948|Arab–Israeli/Iran–Israel proxy wars (since 2023)|28,111|12,205|Israel,Palestine,Lebanon,Syria,Iran,Iraq,Yemen
3|1948|Myanmar civil war (since 2021)|15,917|10,594|Myanmar,India,Bangladesh,Thailand,China
3|1955|Sudanese civil wars (tribal conflicts)|21,994–80,000+|14,790|Sudan,South Sudan,Egypt,Libya,Chad,Ethiopia,Central African Republic
3|1960|Congolese conflicts|7,737–10,000+|4,577|Democratic Republic of the Congo,Central African Republic,South Sudan,Rwanda,Burundi,Uganda
3|1978|Somali Civil War (since 2009)|10,788|7,699|Somalia,Somaliland,Kenya,Ethiopia
3|2002|War in the Sahel and Maghreb|24,046|23,959|Algeria,Benin,Burkina Faso,Cameroon,Chad,Ivory Coast,Libya,Mali,Mauritania,Morocco,Niger,Nigeria,Togo,Tunisia
3|2006|Mexican drug war|8,973–10,767|7,155|Mexico,Belize,El Salvador,Honduras,Guatemala,Nicaragua,United States
3|2011|Yemeni civil war (crisis)|2,940|14,751|Yemen,Saudi Arabia,United Arab Emirates,Israel
3|2014|Russo-Ukrainian war (since 2022)|80,245|57,817|Ukraine,Russia,Belarus
2|1918|Insurgencies in Iran|63|7,060+|Iran,Iraq,Turkey
2|1948|Insurgencies in Pakistan|985|2,543|Pakistan,Afghanistan,Iran
2|1961|Ethiopian civil wars (since 2018)|6,332|7,417|Ethiopia,Eritrea,Somalia,Sudan
2|1964|Colombian conflict|2,293|2,022|Colombia,Venezuela,Ecuador
2|1978|Afghanistan conflicts|4,409|6,442|Afghanistan,Pakistan,Tajikistan
2|1993|Ecuadorian conflict|4,059|3,603|Ecuador,Colombia
2|1998|Civil conflicts in Nigeria|3,200|3,670|Nigeria,Niger,Cameroon,Chad
2|2010|Venezuelan conflict|2,602|444|Venezuela,Colombia
2|2011|Aftermath/Spillover of the Syrian civil war|8,837|1,909|Syria,Israel,Lebanon,Iraq,Turkey
2|2012|Cameroonian conflicts|1,966|1,887|Cameroon,Nigeria,Niger,Chad
2|2012|Central African Republic Civil War|1,276|567|Central African Republic,Cameroon,Democratic Republic of the Congo,South Sudan
2|2018|Haitian conflict|4,828|3,698|Haiti
1|1918|Kurdish nationalist conflicts|300|40+|Iran,Iraq,Syria,Turkey
1|1921|Insurgencies in Turkey|300|5|Turkey,Syria,Iraq
1|1943|Jamaican political conflict|297|260|Jamaica
1|1947|Kashmir conflict|975|295|India,Pakistan,China
1|1954|Insurgencies in India|980|612|India,Myanmar,Bhutan
1|1962|Papua conflict (since 2026)|259|397|Indonesia
1|1969|Civil conflict in the Philippines|537|447|Philippines
1|1972|Insurgencies in Bangladesh|369|358|Bangladesh,Myanmar,India
1|1975|Cabinda War|200|27|Angola
1|1988|Ethnic violence in Papua New Guinea|142|237|Papua New Guinea
1|1992|Brazilian drug war|130+|12+|Brazil
1|2003|Iraqi conflict|576|502|Iraq
1|2011|Libyan crisis|282|217|Libya
1|2017|Insurgency in Cabo Delgado|824|673|Mozambique,Tanzania
1|2022|Honduran gang crackdown|562|698|Honduras
0|1957|Ethnic conflict in Ghana|0+|20|Ghana
0|1962|Cross border attacks in Sabah|3–6|3+|Malaysia,Philippines
0|1970|Western Sahara conflict (since 2020)|54|13|Morocco,Sahrawi Republic
0|1975|Insurgency in Laos|5–75|1|Laos
0|1980|Peruvian conflict (since 2021)|47|44|Peru
0|1982|Casamance conflict|6|5|Senegal,Gambia
0|1988|Nagorno-Karabakh conflict|8|3|Armenia,Azerbaijan
0|1991|North Caucasus conflict|9|3|Russia,Azerbaijan,Georgia
0|2004|Southern Thailand insurgency|51|51|Thailand
0|2005|Insurgency in Paraguay|2|1|Paraguay
0|2013|Islamic insurgency in Egypt|53|18|Egypt
0|2022|Salvadoran gang crackdown|11|9|El Salvador
0|2023|Sri Lankan drug war|60|26–38|Sri Lanka"""
H = ["Skirmishes and clashes (1–99 combat-related deaths in current or previous year)", "Conflicts (100–999 combat-related deaths in current or previous year)",
     "Minor wars (1,000–9,999 combat-related deaths in current or previous year)", "Major wars (10,000 or more combat-related deaths in current or previous year)"]


def page(years=(2025, 2026), rows=R, extra=""):
    out = "<div>"
    for t in (3, 2, 1, 0):
        out += f'<div class="mw-heading"><h3>{H[t]}</h3></div><table class="wikitable"><tbody><tr>' + "".join(
            f"<th>{h}</th>" for h in ("Start of<br>conflict", "Conflict", "Continent", "Location", "Cumulative fatalities",
                                      f"{years[0]} fatalities", f"{years[1]} fatalities")) + "</tr>"
        for r in (rows + extra).split("\n"):
            tier, start, name, a, b, loc = r.split("|")
            if int(tier) != t:
                continue
            locs = "".join(f'<li><span class="flagicon"><a href="#"><img></a></span><a href="#">{x}</a></li>' for x in loc.split(","))
            out += (f'<tr><td>{start}</td><td><div class="plainlist"><ul><li><a href="#">{name}</a><ul><li>Sub-conflict in Iran</li></ul></li></ul></div></td>'
                    f'<td><a>Asia</a></td><td><ul>{locs}</ul></td><td>1,000+<sup>[3]</sup></td><td>{a}<sup>[5][6]</sup></td><td>{b}<sup class="reference"><a href="#cite_note-acled_explorer-5">[5]</a></sup></td></tr>')
        out += "</tbody></table>"
    return out + '<ol><li id="cite_note-acled_explorer-5"><a rel="nofollow" class="external text" href="https://acleddata.com/explorer/">"ACLED Explorer"</a></li></ol></div>'


def x(name, url):
    return f' <a rel="nofollow" class="external text" href="{url}">({name})</a>'


NEWS = ('<div class="current-events-content"><p><b>Armed conflicts and attacks</b></p><ul>'
 '<li><a>Middle Eastern crisis</a><ul><li><a>2026 Iran war</a><ul><li><a>2026 Strait of Hormuz crisis</a>, <a>Iran–South Korea relations</a><ul><li><a>Iran</a> warns the <a>South Korean</a> <a>navy</a> that it will be held responsible for the consequences of expanding its naval operations closer to the <a>Strait of Hormuz</a>, after the <a>Korean parliament</a> approved the move following months of pressure from the <a>United States</a>.'
 + x("Reuters", "https://www.reuters.com/world/asia-pacific/south-korean-parliament-approves-expanded-naval-mission-near-hormuz-2026-12-29/") + '</li></ul></li></ul></li>'
 '<li><a>Yemeni Civil War</a><ul><li><a>Houthi–Saudi conflict</a><ul><li>The <a>Houthis</a> update the death toll from the <a>Saudi Arabian</a> <a>airstrike</a> on <a>Mocha</a>, <a>Yemen</a>, to 37 people killed.'
 + x("Al Jazeera", "https://www.aljazeera.com/amp/news/2026/12/30/yemens-houthis-claim-attacks-on-saudi-energy-sites-warn-red-sea-ports") + x("Reuters", "https://www.reuters.com/world/middle-east/houthi-run-saba-says-more-than-10-killed-reported-saudi-strike-yemens-mocha-2026-12-28/") + '</li></ul></li></ul></li></ul></li>'
 '<li><a>Operation Southern Spear</a><ul><li><a>2026 United States fuel blockade on Cuba</a><ul><li><a>2026 United States attack on Cuba</a><ul><li>The U.S. <a>Federal Aviation Administration</a> scales back its ban on airlines traveling to and from <a>Cuba</a> following U.S. strikes a day earlier.'
 + x("Miami Herald", "https://www.miamiherald.com/news/business/article318773303.html") + '</li></ul></li></ul></li></ul></li>'
 '<li><a>Haitian crisis</a><ul><li><a>Haitian conflict</a><ul><li>The <a>Ivory Coast</a> deploys 750 <a>military personnel</a> to <a>Haiti</a> to join the <a>United Nations</a> <a>Gang Suppression Force</a>, marking the country\'s first military deployment outside of <a>Africa</a>.'
 + x("AP", "https://apnews.com/article/ivory-coast-haiti-gangs-troops-db64904c025e76453ff85682055864d6") + x("UPI", "https://www.upi.com/Top_News/World-News/2026/12/29/1671798559056/") + '</li></ul></li></ul></li>'
 '<li><a>Boko Haram insurgency</a><ul><li>The <a>Cameroonian</a> <a>defense ministry</a> reports that twelve <a>soldiers</a> were killed over the weekend in an ambush by <a>Islamist militants</a> near <a>Lake Chad</a>.'
 + x("AP", "https://apnews.com/article/cameroon-attack-militants-deaths-lake-chad-afe0bb42265de002235423e21a7663e7") + '</li></ul></li></ul>'
 '<p><b>Business and economy</b></p><ul><li>Not a conflict.' + x("AP", "https://apnews.com/x") + '</li></ul></div>')
