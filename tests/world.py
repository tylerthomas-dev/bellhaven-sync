"""Test fixture: a copy of the sandbox as observed on 2026-12-02.

CRM rows (121) and website communities (35) mirror the real sandbox. Streets, ZIPs,
revenue/AR and contact counts are the real values for every account involved in a
change; the rest get synthetic but consistent addresses.
"""
from __future__ import annotations

P = "0015QAPLGS3FVYEEEM"   # Bellhaven Senior Living (Parent Account)
HV = "001FJZYHR7MLFMNPLL"  # Harborview Care Group
CT = "001FWSQ30SFW6S7604"  # Cedar Trail Communities
JP = "001DAAUWV2J3SHQJ34"  # Juniper Point Healthcare
SB = "00139TNDS8HNLUZ5A6"  # Stonebridge Eldercare
MS = "001YRHHXQ5HJ0TCL2U"  # Millstone Health Partners

AL, MC, SNF, IL = "Assisted Living", "Memory Care", "Skilled Nursing", "Independent Living"

# name, id, parent, city, state, care, status
CRM_ROWS = [
    ("Amberly Care Center", "001UXEM0PCSUVRAYPF", SB, "Grand Rapids", "MI", SNF, "Active"),
    ("Amberly Estates", "001DPANQQTRR1LXFY4", JP, "Parma", "OH", AL, "Active"),
    ("Amberly Gardens", "00192CFL38Y0U4Q887", SB, "Pittsburgh", "PA", MC, "Active"),
    ("Amberly Manor", "0015D74ZLRY810RGY5", JP, "Colorado Springs", "CO", AL, "Active"),
    ("Arbors at Bellhaven Dayton", "0010KJFP601YNTZVDA", P, "Dayton", "OH", MC, "Active"),
    ("Aspen Court Assisted Living", "001YQH5RQ9VL8C42GU", "", "Elkhart", "IN", SNF, "Inactive"),
    ("Aspen Court Nursing & Rehabilitation", "001BR49KRHQDR5HCVS", "", "Harrisburg", "PA", SNF, "Active"),
    ("Bellhaven Care Center of Alliance", "00116ETS45BL7DTQP7", P, "Alliance", "OH", SNF, "Active"),
    ("Bellhaven Court of Altoona", "0011D2P3CWSHMF81C8", P, "Altoona", "PA", AL, "Active"),
    ("Bellhaven Crossings of Lima", "001LGFPBJY4N9MB6KL", HV, "Lima", "OH", AL, "Active"),
    ("Bellhaven Gardens of Monroe", "001U1750VLVJAGG1S5", P, "Monroe", "MI", AL, "Active"),
    ("Bellhaven Health Care Center of Ashland", "001RJ0D7Z5MAZN5HX5", P, "Ashland", "OH", SNF, "Active"),
    ("Bellhaven Meadows of Findlay", "001UKEFGADQ8YCZ4YM", "", "Findlay", "OH", AL, "Active"),
    ("Bellhaven Rehab and Nursing of Grove City", "001TZCSTBZFM6K5BGN", P, "Grove City", "OH", SNF, "Active"),
    ("Bellhaven Senior Living (Parent Account)", P, "", "", "", "", "Active"),
    ("Bellhaven Shores of Erie", "001CVBBCSDM7YHN220", P, "Erie", "PA", AL, "Active"),
    ("Bellhaven Terrace of Akron", "0019Y4J61ZBG4R00CD", P, "Akron", "OH", AL, "Active"),
    ("Bellhaven Woods of Toledo", "0014DHACE6WQU3RMM5", P, "Toledo", "OH", MC, "Active"),
    ("Bellhaven of Ashtabula", "001NXP9X46CWEPSLSV", P, "Ashtabula", "OH", SNF, "Active"),
    ("Bellhaven of Coldwater", "0016PVXH4B25HWR7QE", P, "Coldwater", "MI", AL, "Active"),
    ("Bellhaven of Defiance", "001R4PXTUD9R6FNN8V", P, "Defiance", "OH", SNF, "Active"),
    ("Bellhaven of Goshen", "001JQER1RMYKNRLNME", P, "Goshen", "IN", AL, "Active"),
    ("Bellhaven of Kalamazoo", "001NSHWKQD0YJLPQ20", P, "Kalamazoo", "MI", SNF, "Active"),
    ("Bellhaven of Maplewood", "001L3LGR6W69J8DYYV", P, "Maplewood", "OH", AL, "Active"),
    ("Bellhaven of Marietta", "001A34WFSUYHCRBLFT", CT, "Marietta", "OH", SNF, "Active"),
    ("Bellhaven of Marion", "0015L38R1Z5947ZZP7", P, "Marion", "OH", SNF, "Active"),
    ("Bellhaven of Meadville", "001KC1NG7EZDEKKA3T", P, "Meadville", "PA", SNF, "Active"),
    ("Bellhaven of New Carlisle", "001AQGPZ5G5VRES536", P, "New Carlisle", "OH", SNF, "Active"),
    ("Bellhaven of Owosso", "001EGU7BMJ942ZTRE6", P, "Owosso", "MI", AL, "Active"),
    ("Bellhaven of Owosso", "001QU150PM4Z15UA71", P, "Owosso", "MI", AL, "Active"),
    ("Bellhaven of Port Clinton", "001UELXDAKFRKB8932", P, "Port Clinton", "OH", SNF, "Active"),
    ("Bellhaven of Portsmouth", "001CF3LDWVRGL09P4F", P, "Portsmouth", "OH", SNF, "Active"),
    ("Bellhaven of Saline", "001MVVAPY6U5TVYRC4", P, "Saline", "MI", SNF, "Active"),
    ("Bellhaven of Sandusky", "001SXSF4ELF0Z2LGDM", P, "Sandusky", "OH", SNF, "Active"),
    ("Bellhaven of Sycamore Ridge", "00191H7JR16471SZ34", P, "Miamisburg", "OH", AL, "Active"),
    ("Bellhaven of Tiffin", "001U6RW32TY0WSXZZB", CT, "Tiffin", "OH", SNF, "Active"),
    ("Bellhaven of Wooster", "001W5G121A7SMRP58M", P, "Wooster", "OH", SNF, "Active"),
    ("Bristol Manor Assisted Living", "001GSSHJACJUH7SAZW", JP, "Cleveland", "OH", IL, "Active"),
    ("Bristol Manor Care Center", "001UUR3JX8J02F4H60", JP, "Lansing", "MI", MC, "Active"),
    ("Bristol Manor Gardens", "001WC2VPMSRMLGKEFS", JP, "Cleveland", "OH", AL, "Active"),
    ("Bristol Manor Village", "001JRN31SRNB2KFW23", SB, "Cincinnati", "OH", IL, "Active"),
    ("Brookfield Estates", "001AJP0LUZH4MP97NN", SB, "Scranton", "PA", MC, "Active"),
    ("Brookfield Manor", "001YTHGSDPVYZKCEMU", "", "Canton", "OH", AL, "Active"),
    ("Cedar Trail Communities (Parent Account)", CT, "", "", "", "", "Active"),
    ("Cedar Trail of Monroe", "0011AB44D05WLA9HTX", CT, "Monroe", "MI", AL, "Active"),
    ("Cedar Trail of Zanesville", "001H1JMVZWP46D5VUF", CT, "Zanesville", "OH", SNF, "Active"),
    ("Chesterton Senior Commons", "0013NUZQHQUEZ8DXEG", P, "Chesterton", "IN", SNF, "Active"),
    ("Chestnut Grove Estates", "0017M8U4SRVSZUNLJQ", JP, "Parma", "OH", MC, "Active"),
    ("Chestnut Grove Manor", "0016LW0Q6XE146JN6B", SB, "Cleveland", "OH", SNF, "Active"),
    ("Chestnut Grove Rehabilitation Center", "0016QD1DKVTB3RS2HZ", JP, "Scranton", "PA", MC, "Active"),
    ("Chestnut Grove Senior Living", "001R4J81D1FWNQF7WW", JP, "Canton", "OH", SNF, "Active"),
    ("Clearbrook Nursing & Rehabilitation", "001635XYQP9EZ7JGCN", "", "Lansing", "MI", AL, "Active"),
    ("Clearbrook Senior Living", "001BP1CWFQELP1V08N", JP, "Scranton", "PA", MC, "Active"),
    ("Crestwood Commons", "00148CGC4SFDTJTPPR", JP, "Ann Arbor", "MI", IL, "Active"),
    ("Crestwood Manor", "001S10VS057X9M2JX8", JP, "Cincinnati", "OH", MC, "Active"),
    ("Crestwood Village", "0017SSGTAWFPLVXABR", JP, "Mansfield", "OH", IL, "Active"),
    ("Doverdale Place", "001Q0SVXRKXY6GW135", SB, "South Bend", "IN", MC, "Active"),
    ("Doverdale Rehabilitation Center", "001CD6YDT7NCAERSUV", SB, "Harrisburg", "PA", IL, "Active"),
    ("Fox Run Senior Living", "001E49NRPBQGBELSHY", SB, "Elkhart", "IN", AL, "Active"),
    ("Golden Gate Gardens", "001WQE9H25YMEWBARU", "", "Scranton", "PA", SNF, "Active"),
    ("Golden Gate Health Campus", "001X5Q9PV6ZSZH9QVB", "", "Fort Wayne", "IN", SNF, "Active"),
    ("Harborview Care Group (Parent Account)", HV, "", "", "", "", "Active"),
    ("Harborview Nursing & Rehab of Port Clinton", "001JD2MWRA74LTSN24", HV, "Port Clinton", "OH", SNF, "Active"),
    ("Harborview Shores of Erie", "001BLYF02K97SZLZHH", HV, "Erie", "PA", AL, "Active"),
    ("Harvest Hill Assisted Living", "001E1GVNM5FJMBVB7F", SB, "South Bend", "IN", MC, "Inactive"),
    ("Harvest Hill Care Center", "001U1PFB1Q5HMGTNN1", JP, "Youngstown", "OH", AL, "Active"),
    ("Harvest Hill Commons", "001108R31WACG88ZAS", SB, "Allentown", "PA", IL, "Active"),
    ("Harvest Hill Estates", "001FLBJX4DH6BCXLAV", JP, "Springfield", "OH", AL, "Inactive"),
    ("Harvest Hill Health Campus", "001PTS4H6C782Q8ULB", JP, "Elkhart", "IN", SNF, "Active"),
    ("Harvest Hill Nursing & Rehabilitation", "001CRBM9TKD9F721PG", SB, "Youngstown", "OH", IL, "Active"),
    ("Harvest Hill Senior Living", "001CUX47U01QEEA1B7", JP, "Muncie", "IN", MC, "Active"),
    ("Heritage Estates", "001GHXNGX101RS6W00", "", "Grand Rapids", "MI", SNF, "Active"),
    ("Heritage Nursing & Rehabilitation", "0014GZE6WNGWEC5V2U", SB, "Allentown", "PA", IL, "Active"),
    ("Heritage Place", "001N5WGUBLJA45R30X", "", "Youngstown", "OH", SNF, "Active"),
    ("Heritage Village", "0015AGVJ430WV72PF0", JP, "Fort Wayne", "IN", MC, "Active"),
    ("Ivy Gate Village", "0016M7QA3RN7P2VQ9J", "", "Canton", "OH", AL, "Active"),
    ("Juniper Place", "001HSFH7Z9T3HHTXHU", JP, "Pittsburgh", "PA", SNF, "Inactive"),
    ("Juniper Point Healthcare (Parent Account)", JP, "", "", "", "", "Active"),
    ("Juniper Village", "0016N93HJ285TTBB4B", SB, "Harrisburg", "PA", SNF, "Active"),
    ("Kettering Care Centre", "001WR41PYNWXCAE2X4", HV, "Kettering", "OH", SNF, "Active"),
    ("Kettering Nursing & Rehabilitation", "0016KTS1UAWBRXS09J", "", "Kettering", "OH", SNF, "Active"),
    ("Kettering Senior Campus", "001B7XZAA3AFALS9GP", CT, "Kettering", "OH", SNF, "Active"),
    ("Lakeside Commons", "0015ZXZETFJ956SSXU", JP, "Canton", "OH", AL, "Active"),
    ("Maplewood Senior Care Center", "0019M1Z45PGV2DJ971", SB, "Maplewood", "OH", SNF, "Active"),
    ("Meadowbrook Commons", "001D86GEE4YLY5TH5S", JP, "Lansing", "MI", SNF, "Active"),
    ("Meadowbrook Health Campus", "001Z0D5SF5XLCWC23P", SB, "Pittsburgh", "PA", AL, "Active"),
    ("Meadowbrook Place", "0016UKUD5Q6TLUPWDY", SB, "Lansing", "MI", MC, "Active"),
    ("Meadowbrook Senior Living", "0015MU8AUMAK4S60L9", JP, "Lansing", "MI", IL, "Inactive"),
    ("Millstone Care of Sandusky", "0017JP8Z1UQ763BVK3", MS, "Sandusky", "OH", SNF, "Active"),
    ("Millstone Health Partners", MS, "", "", "", "", "Active"),
    ("Monroe Gardens Care Center", "00159PL81N38KM4FHM", HV, "Monroe", "MI", AL, "Active"),
    ("Northfield Care Center", "001AUYU58KMWDYXQA6", SB, "South Bend", "IN", SNF, "Active"),
    ("Northfield Rehabilitation Center", "00199LM13DSYJ6EBNG", "", "Columbus", "OH", SNF, "Inactive"),
    ("Oakmont Rehabilitation Center", "001CBDQSNJUVEG0HDH", SB, "Youngstown", "OH", IL, "Active"),
    ("Prairie View Estates", "001D7LLN6KBKRF7NYE", JP, "Elkhart", "IN", IL, "Active"),
    ("Riverbend Manor Care Center", "001RJU1X4NBWC1Q0G7", P, "Chagrin Falls", "OH", AL, "Active"),
    ("Rosewood Care Center", "0018L6DVPRS7Y0QPRM", SB, "Cincinnati", "OH", MC, "Active"),
    ("Rosewood Gardens", "001LBTBSAQ54KNX4WG", JP, "Columbus", "OH", SNF, "Active"),
    ("Rosewood Manor", "0017B6CMNGFQ8MB8YS", "", "Cincinnati", "OH", AL, "Active"),
    ("Rosewood Nursing & Rehabilitation", "001N7WFJCG16TZGL6Y", SB, "Pittsburgh", "PA", MC, "Active"),
    ("Rosewood Senior Living", "001C073YV3VB0YQDBR", SB, "Scranton", "PA", MC, "Active"),
    ("Rosewood Village", "001KC7UVYEYAZ8M6GN", "", "Springfield", "OH", SNF, "Active"),
    ("Silver Birch Assisted Living", "001RJFTJ3XYSUDV3KG", JP, "Harrisburg", "PA", MC, "Active"),
    ("Silver Birch Rehabilitation Center", "001SQ3L8LDXR02QLVG", "", "Flint", "MI", AL, "Active"),
    ("Sterling Oaks Gardens", "001PFE1QRNNGC5XS9U", JP, "Columbus", "OH", MC, "Inactive"),
    ("Stonebridge Eldercare", SB, "", "", "", "", "Active"),
    ("Stonebridge Senior Living", "001PH31GJV5JATTYR4", SB, "Flint", "MI", MC, "Active"),
    ("Sunny Acres Retirement Home", "0017MN2JYAJBDS8WQZ", P, "Portage", "MI", MC, "Active"),
    ("Timber Ridge Health Campus", "0016UJWS19L5NT0FVX", JP, "Elkhart", "IN", MC, "Active"),
    ("Timber Ridge Nursing & Rehabilitation", "001TNJACR5MSJBBCJ6", SB, "Fort Wayne", "IN", IL, "Active"),
    ("Timber Ridge Village", "001UTL2M7C6E7SD74K", SB, "Muncie", "IN", AL, "Active"),
    ("Union Square Senior Living", "001GNU41AVXZRLLJ9P", JP, "New Albany", "OH", AL, "Active"),
    ("Willowbrook Assisted Living", "001JL9B1K2SX8PLC0G", "", "Flint", "MI", AL, "Active"),
    ("Willowbrook Commons", "0019JN0ZZPVQDTQQP9", JP, "Harrisburg", "PA", AL, "Inactive"),
    ("Willowbrook Gardens", "001Q1NFCVW57WXGXZ1", "", "Cleveland", "OH", IL, "Active"),
    ("Willowbrook Nursing & Rehabilitation", "001S2E8GJCGHSWXU8F", "", "Fort Wayne", "IN", IL, "Inactive"),
    ("Winding Creek Assisted Living", "001DZYWL58F82VGFMR", SB, "Elkhart", "IN", AL, "Active"),
    ("Winding Creek Commons", "001MNE59UM9H78PVEG", JP, "Elkhart", "IN", SNF, "Active"),
    ("Winding Creek Estates", "0014RVA32X0EBHFHRN", "", "Scranton", "PA", AL, "Active"),
    ("Winding Creek Gardens", "001GZJ85RDBHCV1HG9", JP, "Ann Arbor", "MI", AL, "Active"),
    ("Winding Creek Health Campus", "001EXHQSTKFJW1S18Z", "", "Scranton", "PA", IL, "Active"),
]

# Real details read from the sandbox CRM: id -> (street, zip, phone, revenue, ar, contacts)
CRM_DETAILS = {
    "00116ETS45BL7DTQP7": ("1785 Freshley Ave", "44601", "(734) 358-4538", 0, 0, 0),
    "001LGFPBJY4N9MB6KL": ("3115 N Cole St", "45801", "(734) 872-9575", 47000, 0, 1),
    "001U1750VLVJAGG1S5": ("750 Stewart Rd", "48162", "(814) 291-2902", 0, 0, 1),
    "001UKEFGADQ8YCZ4YM": ("1800 N Blanchard St", "45840", "(330) 975-2492", 22000, 0, 1),
    "001CVBBCSDM7YHN220": ("4930 W Lake Rd", "16505", "(419) 495-1741", 0, 0, 1),
    "0016PVXH4B25HWR7QE": ("90 N Michigan Ave", "49036", "(814) 581-1138", 0, 0, 0),
    "001L3LGR6W69J8DYYV": ("210 Orchard Ln", "44280", "(614) 250-9447", 0, 0, 1),
    "001A34WFSUYHCRBLFT": ("805 Colegate Drive", "45750", "(419) 353-5019", 51250, 3800, 0),
    "001EGU7BMJ942ZTRE6": ("1120 W Main St", "48867", "(734) 503-1363", 0, 0, 1),
    "001QU150PM4Z15UA71": ("1120 West Main Street", "48867", "(330) 383-5991", 0, 0, 1),
    "001UELXDAKFRKB8932": ("1420 Harbor Point Dr", "43452", "(614) 512-8712", 0, 0, 2),
    "001SXSF4ELF0Z2LGDM": ("2715 Columbus Ave", "44870", "(260) 212-1086", 130000, 5200, 1),
    "001U6RW32TY0WSXZZB": ("45 St Lawrence Dr", "44883", "(614) 829-9278", 84000, 12400, 0),
    "0011AB44D05WLA9HTX": ("750 Stewart Road", "48162", "(216) 748-7799", 0, 0, 0),
    "001H1JMVZWP46D5VUF": ("2680 Maple Avenue", "43701", "(517) 817-8191", 0, 0, 1),
    "0013NUZQHQUEZ8DXEG": ("1250 Northwest Franklin St", "46304", "(216) 551-3978", 0, 0, 2),
    "001JD2MWRA74LTSN24": ("1420 Harbor Point Drive", "43452", "(216) 314-1338", 0, 0, 0),
    "001BLYF02K97SZLZHH": ("4930 West Lake Road", "16505", "(517) 775-8456", 0, 0, 0),
    "001WR41PYNWXCAE2X4": ("3313 Wilmington Pike", "45429", "(419) 600-2603", 0, 0, 0),
    "0016KTS1UAWBRXS09J": ("3313 Wilmington Pike", "45429", "(216) 345-3441", 0, 0, 0),
    "001B7XZAA3AFALS9GP": ("3313 Wilmington Pk", "45429", "(517) 646-8751", 0, 0, 0),
    "0019M1Z45PGV2DJ971": ("431 Main St", "44280", "(614) 773-5688", 0, 0, 0),
    "0017JP8Z1UQ763BVK3": ("2715 Columbus Ave", "44870", "(614) 307-3608", 0, 0, 0),
    "00159PL81N38KM4FHM": ("750 Stewart Rd", "48162", "(330) 501-4496", 0, 0, 0),
    "001RJU1X4NBWC1Q0G7": ("150 River St", "44022", "(517) 457-9548", 0, 0, 1),
    "0017MN2JYAJBDS8WQZ": ("8060 Willow Creek Lane", "49024", "(216) 898-7925", 0, 0, 0),
    "001GNU41AVXZRLLJ9P": ("240 Market St", "43054", "(260) 782-4620", 0, 0, 1),
}

# Website: slug, name, street, city, state, zip, phone, offerings, page (1-3, 0 = homepage only)
SITE = [
    ("bellhaven-of-maplewood", "Bellhaven of Maplewood", "210 Orchard Lane", "Maplewood", "OH", "44280", "(614) 250-9447", ["Assisted Living"], 1),
    ("bellhaven-of-new-carlisle", "Bellhaven of New Carlisle", "900 Dayton Rd", "New Carlisle", "OH", "45344", "(937) 555-0101", ["Short-Term Rehabilitation & Nursing"], 1),
    ("bellhaven-of-wooster", "Bellhaven of Wooster", "1200 Cleveland Rd", "Wooster", "OH", "44691", "(330) 555-0102", ["Short-Term Rehabilitation & Nursing"], 1),
    ("bellhaven-terrace-of-akron", "Bellhaven Terrace of Akron", "500 W Market St", "Akron", "OH", "44303", "(330) 555-0103", ["Assisted Living"], 1),
    ("bellhaven-of-saline", "Bellhaven of Saline", "200 Woodland Dr", "Saline", "MI", "48176", "(734) 555-0104", ["Short-Term Rehabilitation & Nursing"], 1),
    ("bellhaven-of-goshen", "Bellhaven of Goshen", "1500 Elkhart Rd", "Goshen", "IN", "46526", "(574) 555-0105", ["Assisted Living"], 1),
    ("bellhaven-of-meadville", "Bellhaven of Meadville", "100 Park Ave", "Meadville", "PA", "16335", "(814) 555-0106", ["Short-Term Rehabilitation & Nursing"], 1),
    ("bellhaven-of-defiance", "Bellhaven of Defiance", "1700 Baltimore St", "Defiance", "OH", "43512", "(419) 555-0107", ["Short-Term Rehabilitation & Nursing"], 1),
    ("bellhaven-woods-of-toledo", "Bellhaven Woods of Toledo", "4500 Sylvania Ave", "Toledo", "OH", "43623", "(419) 555-0108", ["Memory Support"], 1),
    ("bellhaven-of-marion", "Bellhaven of Marion", "300 Delaware Ave", "Marion", "OH", "43302", "(740) 555-0109", ["Short-Term Rehabilitation & Nursing"], 1),
    ("bellhaven-of-kalamazoo", "Bellhaven of Kalamazoo", "2000 Oakland Dr", "Kalamazoo", "MI", "49008", "(269) 555-0110", ["Short-Term Rehabilitation & Nursing"], 1),
    ("bellhaven-court-of-altoona", "Bellhaven Court of Altoona", "1500 Plank Rd", "Altoona", "PA", "16602", "(814) 555-0111", ["Assisted Living"], 1),
    ("bellhaven-rehabilitation-nursing-of-grove-city", "Bellhaven Rehabilitation & Nursing of Grove City", "3700 Broadway", "Grove City", "OH", "43123", "(614) 555-0112", ["Short-Term Rehabilitation & Nursing"], 1),
    ("bellhaven-at-sycamore-ridge", "Bellhaven at Sycamore Ridge", "60 Sycamore Ridge Rd", "Miamisburg", "OH", "45342", "(937) 555-0113", ["Assisted Living"], 1),
    ("the-arbors-at-bellhaven-dayton", "The Arbors at Bellhaven - Dayton", "1100 Far Hills Ave", "Dayton", "OH", "45419", "(937) 555-0114", ["Memory Support"], 1),
    ("bellhaven-healthcare-centre-of-ashland", "Bellhaven Healthcare Centre of Ashland", "1000 Claremont Ave", "Ashland", "OH", "44805", "(419) 555-0115", ["Short-Term Rehabilitation & Nursing"], 1),
    ("bellhaven-of-port-clinton", "Bellhaven of Port Clinton", "1420 Harbor Point Dr", "Port Clinton", "OH", "43452", "(330) 733-6423", ["Short-Term Rehabilitation & Nursing"], 2),
    ("bellhaven-shores-of-erie", "Bellhaven Shores of Erie", "4930 W Lake Rd", "Erie", "PA", "16505", "(614) 792-9343", ["Assisted Living", "Memory Support"], 2),
    ("bellhaven-of-kettering", "Bellhaven of Kettering", "3313 Wilmington Pike", "Kettering", "OH", "45429", "(231) 269-5449", ["Short-Term Rehabilitation & Nursing"], 2),
    ("bellhaven-gardens-of-monroe", "Bellhaven Gardens of Monroe", "750 Stewart Rd", "Monroe", "MI", "48162", "(814) 412-2218", ["Assisted Living"], 2),
    ("bellhaven-of-tiffin", "Bellhaven of Tiffin", "45 St Lawrence Dr", "Tiffin", "OH", "44883", "(260) 589-2589", ["Short-Term Rehabilitation & Nursing"], 2),
    ("bellhaven-of-marietta", "Bellhaven of Marietta", "805 Colegate Dr", "Marietta", "OH", "45750", "(614) 337-1967", ["Short-Term Rehabilitation & Nursing"], 2),
    ("bellhaven-crossings-of-lima", "Bellhaven Crossings of Lima", "3115 N Cole St", "Lima", "OH", "45801", "(231) 539-3617", ["Assisted Living"], 2),
    ("bellhaven-of-zanesville", "Bellhaven of Zanesville", "2680 Maple Ave", "Zanesville", "OH", "43701", "(814) 599-2533", ["Short-Term Rehabilitation & Nursing"], 2),
    ("bellhaven-of-chagrin-falls", "Bellhaven of Chagrin Falls", "150 River St", "Chagrin Falls", "OH", "44022", "(231) 283-7448", ["Assisted Living"], 2),
    ("bellhaven-willow-creek", "Bellhaven Willow Creek", "8060 Willow Creek Ln", "Portage", "MI", "49024", "(419) 394-5494", ["Memory Support"], 2),
    ("bellhaven-of-ashtabula", "Bellhaven of Ashtabula", "2400 Lake Ave", "Ashtabula", "OH", "44004", "(440) 555-0116", ["Short-Term Rehabilitation & Nursing"], 2),
    ("bellhaven-of-owosso", "Bellhaven of Owosso", "1120 W Main St", "Owosso", "MI", "48867", "(734) 503-1363", ["Assisted Living"], 2),
    ("bellhaven-of-portsmouth", "Bellhaven of Portsmouth", "1200 Gallia St", "Portsmouth", "OH", "45662", "(740) 555-0117", ["Short-Term Rehabilitation & Nursing"], 2),
    ("bellhaven-of-batavia", "Bellhaven of Batavia", "2000 Hospital Dr", "Batavia", "OH", "45103", "(231) 698-3092", ["Short-Term Rehabilitation & Nursing"], 2),
    ("bellhaven-at-union-square", "Bellhaven at Union Square", "118 Union Square Dr", "New Albany", "OH", "43054", "(330) 519-9639", ["Assisted Living"], 2),
    ("bellhaven-of-carlisle", "Bellhaven of Carlisle", "640 Walnut Bottom Rd", "Carlisle", "PA", "17015", "(260) 386-7765", ["Short-Term Rehabilitation & Nursing"], 2),
    ("amberly-manor", "Amberly Manor", "4390 Darrow Rd", "Hudson", "OH", "44236", "(330) 228-4392", ["Assisted Living"], 3),
    ("bellhaven-of-chesterton", "Bellhaven of Chesterton", "1250 NW Franklin Street", "Chesterton", "IN", "46304", "(216) 551-3978", ["Short-Term Rehabilitation & Nursing"], 3),
    ("bellhaven-meadows-of-findlay", "Bellhaven Meadows of Findlay", "1800 N Blanchard St", "Findlay", "OH", "45840", "(231) 533-2969", ["Assisted Living", "Memory Support"], 0),
]

# CRM street variants for the confident matches (exercise normalization: Road/Rd, West/W ...)
CONFIDENT_CRM_STREETS = {
    "001AQGPZ5G5VRES536": ("900 Dayton Road", "45344"),
    "001W5G121A7SMRP58M": ("1200 Cleveland Rd", "44691"),
    "0019Y4J61ZBG4R00CD": ("500 West Market Street", "44303"),
    "001MVVAPY6U5TVYRC4": ("200 Woodland Dr", "48176"),
    "001JQER1RMYKNRLNME": ("1500 Elkhart Rd", "46526"),
    "001KC1NG7EZDEKKA3T": ("100 Park Avenue", "16335"),
    "001R4PXTUD9R6FNN8V": ("1700 Baltimore St", "43512"),
    "0014DHACE6WQU3RMM5": ("4500 Sylvania Ave", "43623"),
    "0015L38R1Z5947ZZP7": ("300 Delaware Ave", "43302"),
    "001NSHWKQD0YJLPQ20": ("2000 Oakland Drive", "49008"),
    "0011D2P3CWSHMF81C8": ("1500 Plank Rd", "16602"),
    "001TZCSTBZFM6K5BGN": ("3700 Broadway", "43123"),
    "00191H7JR16471SZ34": ("60 Sycamore Ridge Rd", "45342"),
    "0010KJFP601YNTZVDA": ("1100 Far Hills Ave", "45419"),
    "001RJ0D7Z5MAZN5HX5": ("1000 Claremont Ave", "44805"),
    "001NXP9X46CWEPSLSV": ("2400 Lake Ave", "44004"),
    "001CF3LDWVRGL09P4F": ("1200 Gallia St", "45662"),
}


def crm_accounts() -> list[dict]:
    """Canonical-field records; the mock server renders them in an API dialect."""
    out = []
    for i, (name, aid, parent, city, state, care, status) in enumerate(CRM_ROWS):
        if aid in CRM_DETAILS:
            street, zp, phone, rev, ar, _ = CRM_DETAILS[aid]
        elif aid in CONFIDENT_CRM_STREETS:
            street, zp = CONFIDENT_CRM_STREETS[aid]
            phone, rev, ar = f"(555) 010-{i:04d}", 0, 0
        elif city:
            street, zp, phone, rev, ar = f"{100 + i * 7} {name.split()[0]} Blvd", f"{40000 + i:05d}", f"(555) 020-{i:04d}", 0, 0
        else:  # parent accounts
            street, zp, phone, rev, ar = "", "", "", 0, 0
        out.append({"id": aid, "name": name, "parent_id": parent, "street": street, "city": city, "state": state,
                    "zip": zp, "phone": phone, "care_type": care, "status": status, "note": "",
                    "duplicate_of": "", "chow_current": "", "lifetime_revenue": rev, "outstanding_ar": ar})
    return out


def contact_counts() -> dict[str, int]:
    counts = {aid: d[5] for aid, d in CRM_DETAILS.items()}
    for aid in CONFIDENT_CRM_STREETS:
        counts.setdefault(aid, 1)
    return counts


# What a correct run must propose: kind -> set of (subject account / slug, target)
EXPECTED = {
    "fix": {
        ("001LGFPBJY4N9MB6KL", "parent"),            # Lima: revenue, no AR -> re-parent directly
        ("001UKEFGADQ8YCZ4YM", "parent"),            # Findlay: no parent -> Bellhaven
        ("0017MN2JYAJBDS8WQZ", "name"),              # Sunny Acres -> Bellhaven Willow Creek
        ("001RJU1X4NBWC1Q0G7", "name"),              # Riverbend -> Bellhaven of Chagrin Falls
        ("0013NUZQHQUEZ8DXEG", "name"),              # Chesterton Senior Commons -> Bellhaven of Chesterton
        ("001H1JMVZWP46D5VUF", "name+parent"),       # Cedar Trail of Zanesville -> Bellhaven of Zanesville
        ("0016KTS1UAWBRXS09J", "name+parent"),       # Kettering survivor (3 records at one address)
    },
    "chow_split": {("001A34WFSUYHCRBLFT", "new"), ("001U6RW32TY0WSXZZB", "new")},  # Marietta, Tiffin
    "create": {("bellhaven-of-batavia", "new"), ("bellhaven-of-carlisle", "new"),
               ("amberly-manor", "new"), ("bellhaven-at-union-square", "new")},
    "duplicate": {
        ("001WR41PYNWXCAE2X4", "0016KTS1UAWBRXS09J"), ("001B7XZAA3AFALS9GP", "0016KTS1UAWBRXS09J"),
        ("00159PL81N38KM4FHM", "001U1750VLVJAGG1S5"), ("0011AB44D05WLA9HTX", "001U1750VLVJAGG1S5"),
        ("001JD2MWRA74LTSN24", "001UELXDAKFRKB8932"), ("001BLYF02K97SZLZHH", "001CVBBCSDM7YHN220"),
        ("001QU150PM4Z15UA71", "001EGU7BMJ942ZTRE6"),
    },
    "chow_link": {("001SXSF4ELF0Z2LGDM", "0017JP8Z1UQ763BVK3")},   # Sandusky sold to Millstone
    "orphan": {("00116ETS45BL7DTQP7", "Needs Review"), ("0016PVXH4B25HWR7QE", "Needs Review")},
}
