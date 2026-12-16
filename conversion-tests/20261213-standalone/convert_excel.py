#!/usr/bin/env python3
import argparse, base64, gzip, hashlib, json, math, re, shutil, unicodedata
from pathlib import Path
from collections import Counter
import openpyxl

VENUES = {"札幌":"sapporo", "函館":"hakodate", "福島":"fukushima", "新潟":"niigata", "東京":"tokyo", "中山":"nakayama", "中京":"chukyo", "京都":"kyoto", "阪神":"hanshin", "小倉":"kokura"}
DIRECTIONS = {"札幌":"右", "函館":"右", "福島":"右", "新潟":"左", "東京":"左", "中山":"右", "中京":"左", "京都":"右", "阪神":"右", "小倉":"右"}
def sha256_bytes(data): return hashlib.sha256(data).hexdigest()
def git_blob_sha(data): return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
def val(v): return None if v is None else v
def rgb_hex(color):
    if color is None or color.type != "rgb": return None
    raw = str(color.rgb or "")
    if len(raw) == 8: raw = raw[-6:]
    return "#" + raw.upper() if re.fullmatch(r"[0-9A-Fa-f]{6}", raw) else None
def font_color_signature(cell):
    color = cell.font.color
    if color is None: return None
    if color.type == "rgb": return ("rgb", color.rgb, color.tint)
    if color.type == "theme": return ("theme", color.theme, color.tint)
    if color.type == "indexed": return ("indexed", color.indexed, color.tint)
    return (color.type, str(color), color.tint)
def affiliation_fields(ws, row):
    affiliation = val(ws.cell(row,6).value)
    valid = affiliation not in (None, "") and font_color_signature(ws.cell(row,6)) == font_color_signature(ws.cell(row,7))
    return {"jockeyAffiliation": affiliation, "trainerAffiliation": affiliation}, valid
def select_turn_record(turn_rows, direction):
    if direction not in ("右", "左"): return None
    label = direction + "回"
    return next((x for x in turn_rows if x.get("label") == label), None)
def style(cell):
    result = {}
    if cell.fill.fill_type:
        bg = rgb_hex(cell.fill.fgColor)
        if bg:
            rgb = [int(bg[1+i:3+i], 16) for i in (0,2,4)]
            if bg.upper() != "#E8E8C8" and not (rgb[0] == rgb[1] == rgb[2]):
                result["backgroundColor"] = bg
    fg = rgb_hex(cell.font.color)
    if fg: result["textColor"] = fg
    return result or None
def sparse_row(ws, row):
    # BD:BI contain non-display jockey/trainer/sire statistics; exclude them from JSON.
    return {"row": row, "cells": {openpyxl.utils.get_column_letter(c): val(ws.cell(row,c).value)
        for c in range(1,91) if c not in range(56,62) and ws.cell(row,c).value is not None}}
def parse_race(ws):
    h = str(ws["A1"].value or "")
    dm = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", h)
    date = f"{dm.group(1)}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}" if dm else None
    venue = next((v for v in VENUES if v in h), None)
    meeting = re.search(r"\d+回(?:札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\d+日目", h)
    fm = re.search(r"(\d+)頭", h); tm = re.search(r"\[(\d{2}:\d{2})発走\]", h)
    raw_title = str(ws["A2"].value or "")
    nm = re.search(r"【(.*?)Ｒ】", raw_title)
    no = int(unicodedata.normalize("NFKC", nm.group(1))) if nm else None
    special_name = re.sub(r"^.*?】", "", raw_title).strip()
    condition = str(ws["A3"].value or "").strip()
    cm = re.search(r"(ダート|芝)\s*(\d{3,4})m", condition)
    wt = re.search(r"\((定量|ハンデ|別定|馬齢)\)", condition)
    pre_course = condition[:cm.start()].strip() if cm else condition
    base_match = re.match(r"^(.*?)(?=\(|\[|\s|$)", pre_course)
    base_title = base_match.group(1).strip() if base_match else pre_course
    name = special_name or base_title
    class_label = pre_course[len(base_title):].strip() if pre_course.startswith(base_title) else ""
    if wt:
        class_label = class_label.replace(f"({wt.group(1)})", "", 1).strip()
    return {"id":f"test-{date}-{VENUES.get(venue,'unknown')}-{no}","date":date,"venue":venue,
        "raceNumber":no,"name":name,"surface":cm.group(1) if cm else None,
        "distanceM":int(cm.group(2)) if cm else None,"direction":DIRECTIONS.get(venue),
        "fieldSize":int(fm.group(1)) if fm else None,"meetingLabel":meeting.group(0) if meeting else None,
        "startTime":tm.group(1) if tm else None,"weightType":wt.group(1) if wt else None,
        "classLabel":class_label,"conditionRaw":condition,"sourceHeader":h}
def run(ws,row,i):
    starts=[8,34,60]; pass_starts=[29,55,81]; style_cols=[33,59,85]; base=starts[i]
    offsets={"dateRaw":0,"courseRaw":1,"ageClass":2,"class":3,"raceName":4,"weight":5,
      "jockey":6,"bodyWeight":7,"bodyWeightChange":8,"going":9,"fieldSize":11,"horseNumber":12,
      "popularity":13,"finish":14,"margin":15,"index":16,"last3F":17,"last3FRank":18,"interval":19,"blinkers":20}
    x={k:val(ws.cell(row,base+o).value) for k,o in offsets.items()}
    x["passingOrder"]=[val(ws.cell(row,pass_starts[i]+j).value) for j in range(4)]
    x["runningStyleRaw"]=val(ws.cell(row,style_cols[i]).value); x["label"]=["前走","2走前","3走前"][i]
    return x
def valid_frame(frame):
    return isinstance(frame, (int, float)) and math.isfinite(frame) and float(frame).is_integer() and 1 <= int(frame) <= 8
def run_exists(x):
    return any(x.get(k) not in (None, "") for k in ("dateRaw", "courseRaw", "raceName", "jockey", "finish"))
def item(label, values, source_label=None):
    if label is None or str(label).strip()=="": return None
    x={"label":str(label).strip(),"record":[val(v) for v in values]}
    if source_label: x["sourceLabel"]=source_label
    return x
def data_block(ws,hn):
    matches=[r for r in range(32,ws.max_row+1) if ws.cell(r,2).value==hn and isinstance(ws.cell(r,1).value,(int,float))]
    if len(matches)!=1: return None,{},None,{"rows":[]}
    start=matches[0]; rows=[start+i for i in range(4)]
    overall=[]; distance=[]; course=[]; terrain=[]; turn=[]; frames=[]
    for r in rows:
        overall.append(item(ws.cell(r,5).value,[ws.cell(r,c).value for c in range(6,10)]))
        distance.append(item(ws.cell(r,10).value,[ws.cell(r,c).value for c in range(11,15)]))
        course.append(item(ws.cell(r,15).value,[ws.cell(r,c).value for c in range(16,20)]))
        terrain.append(item(ws.cell(r,26).value,[ws.cell(r,c).value for c in range(27,31)]))
        if ws.cell(r,31).value in ("右回","左回"):
            turn.append(item(ws.cell(r,31).value,[ws.cell(r,c).value for c in range(32,36)]))
        fl=ws.cell(r,45).value
        frames.append(item(fl,[ws.cell(r,c).value for c in range(46,50)],
            str(fl) if re.fullmatch(r"[１-８1-8]枠",str(fl or "")) else None))
    rotation=item(ws.cell(rows[0],22).value,[ws.cell(rows[1],c).value for c in range(22,26)])
    season=item(ws.cell(rows[2],22).value,[ws.cell(rows[3],c).value for c in range(22,26)])
    late=None
    for r in rows:
        if ws.cell(r,50).value=="出遅れ率" and ws.cell(r,51).value is not None:
            late={"label":"出遅れ率","value":f"{float(ws.cell(r,51).value)*100:g}%"}
    tabs={"detail":{"overall":[x for x in overall if x]},
      "distanceCourse":{"distanceBands":[x for x in distance if x],"courseRecords":[x for x in course if x]},
      "conditions":{"rotation":[rotation] if rotation else [],"season":[season] if season else [],
        "terrain":[x for x in terrain if x],"frameRecords":[x for x in frames if x],"turn":turn}}
    return val(ws.cell(start,1).value),tabs,late,{"rows":[sparse_row(ws,r) for r in range(start,start+5)]}
def comments(ws):
    groups={}; current=None
    for r in range(131,ws.max_row+1):
        n,b=ws.cell(r,1).value,ws.cell(r,2).value
        if isinstance(n,(int,float)) and b:
            current=int(n); header=str(b)
            groups[current]={"header":header,"isIchioshi":"【イチ押し】" in header,
                "current":None,"oneWeekBefore":None,"audit":[]}
        elif current is not None and b:
            raw=str(b); is_week=raw.startswith("【１週前コメント】")
            body=raw[len("【１週前コメント】"):] if is_week else raw
            kind="oneWeekBefore" if is_week else "current"
            m=re.search(r"[\(（]([^()（）\r\n]{1,20}記者)[\)）]\s*$",body)
            trailing = re.search(r"[\(（][^()（）\r\n]*記者[^()（）\r\n]*[\)）]\s*$",body)
            if trailing and not m:
                groups[current]["signatureAmbiguous"] = True
                groups[current]["audit"].append({"kind":kind,"raw":raw,"error":"ambiguous reporter signature"})
                continue
            removed=m.group(1) if m else ""; cleaned=body[:m.start()] if m else body
            groups[current][kind]=cleaned
            groups[current]["audit"].append({"kind":kind,"raw":raw,"cleaned":cleaned,"removedSignature":removed})
    return groups
def comment_header_matches(header, horse_name):
    normalized = re.sub(r"^【イチ押し】", "", str(header or ""))
    return normalized.startswith(str(horse_name) + "【")
def build_race(ws):
    race=parse_race(ws); n=race["fieldSize"]; cg=comments(ws); horses=[]; errors=[]
    for row in range(5,5+n):
        hn,name=ws.cell(row,1).value,ws.cell(row,2).value
        if not isinstance(hn,(int,float)) or not name: errors.append(f"missing horse row {row}"); continue
        hn=int(hn); frame,tabs,late,raw=data_block(ws,hn)
        if not raw["rows"] or raw["rows"][0]["cells"].get("B")!=hn: errors.append(f"DATA mismatch {hn}")
        if not valid_frame(frame): errors.append(f"invalid or missing frame number {hn}: {frame}")
        # Column F explicitly identifies the jockey affiliation. In the supplied workbook,
        # the trainer cell (G) mirrors that affiliation through its source font color for all
        # 181 horses; retain the affiliation as separate profile fields for both display labels.
        affiliations, affiliation_valid = affiliation_fields(ws,row)
        if not affiliation_valid:
            errors.append(f"missing or inconsistent jockey/trainer affiliation {hn}")
        profile={"sexAge":val(ws.cell(row,3).value),"handicapWeight":val(ws.cell(row,4).value),
          "jockeyRaw":val(ws.cell(row,5).value),"trainer":val(ws.cell(row,7).value), **affiliations}
        ps={}
        for k,c in [("horseNumber",1),("horseName",2),("sexAge",3),("handicapWeight",4),("jockeyRaw",5),("trainer",7)]:
            z=style(ws.cell(row,c))
            if z: ps[k]=z
        peds={}
        for k,c in [("sire",86),("dam",87),("damsire",88)]:
            z=style(ws.cell(row,c))
            if z: peds[k]=z
        pedigree={"sire":re.sub(r"^父\s*","",str(ws.cell(row,86).value or "")).strip(),
          "dam":val(ws.cell(row,87).value),"damsire":re.sub(r"^[ＢB]\s*","",str(ws.cell(row,88).value or "")).strip(),
          "sourceStyles":peds}
        runs=[]; run_styles=[]; starts=[8,34,60]; pass_starts=[29,55,81]; style_cols=[33,59,85]
        for i in range(3):
            run_data=run(ws,row,i)
            if run_exists(run_data): runs.append(run_data)
            base=starts[i]; sm={}
            cm={"dateRaw":base,"courseRaw":base+1,"ageClass":base+2,"class":base+3,"raceName":base+4,
              "weight":base+5,"jockey":base+6,"bodyWeight":base+7,"bodyWeightChange":base+8,"going":base+9,
              "fieldSize":base+11,"horseNumber":base+12,"popularity":base+13,"finish":base+14,"margin":base+15,
              "index":base+16,"last3F":base+17,"last3FRank":base+18,"interval":base+19,"blinkers":base+20}
            for k,c in cm.items():
                z=style(ws.cell(row,c))
                if z: sm[k]=z
            pss=[style(ws.cell(row,pass_starts[i]+j)) for j in range(4)]
            if any(pss): sm["passingOrder"]=pss
            z=style(ws.cell(row,style_cols[i]))
            if z: sm["runningStyleRaw"]=z
            run_styles.append(sm)
        c=cg.get(hn,{})
        if not c.get("header") or not comment_header_matches(c["header"], str(name)):
            errors.append(f"comment horse name mismatch {hn}: {name}")
        if c.get("signatureAmbiguous"): errors.append(f"ambiguous comment signature {hn}")
        comments_obj={"current":{"text":c.get("current"),"isIchioshi":c.get("isIchioshi",False)}}
        if c.get("oneWeekBefore") is not None: comments_obj["oneWeekBefore"]={"text":c["oneWeekBefore"]}
        all_record=next((x for x in tabs["detail"]["overall"] if x["label"]=="全着"),None)
        if race.get("direction") not in ("右","左"):
            errors.append(f"unknown venue direction {hn}: {race.get('direction')}")
        turn_label=(race["direction"] + "回") if race.get("direction") in ("右","左") else None
        turn_record=select_turn_record(tabs["conditions"]["turn"],race.get("direction"))
        if turn_label and turn_record is None:
            errors.append(f"missing {turn_label} DATA record {hn}")
        if turn_record and (not isinstance(turn_record.get("record"),list) or len(turn_record["record"])!=4):
            errors.append(f"invalid {turn_label} DATA record {hn}")
        horses.append({"horseNumber":hn,"horseName":str(name),"frameNumber":frame,"profile":profile,
          "pedigree":pedigree,"recentRuns":runs,
          "topSummary":{"allRecord":all_record,"turnRecord":turn_record,"lateStartRate":late},
          "dataTabs":tabs,"comments":comments_obj,"sourceStyles":{"profile":ps,"recentRuns":[run_styles[i] for i in range(3) if run_exists(run(ws,row,i))]},
          "sourceRaw":{"dataBlock":raw},
          "sourceAudit":{"commentHeader":c.get("header"),"commentSignatureAudit":c.get("audit",[])}})
    if set(cg)!=set(range(1,n+1)): errors.append("comment horse number set mismatch")
    if len(horses)!=n: errors.append("horse count mismatch")
    return {"race":race,"horses":horses},errors
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("excel",type=Path); ap.add_argument("--output",type=Path,default=Path("output"))
    args=ap.parse_args(); out=args.output
    if out.exists(): shutil.rmtree(out)
    (out/"parts").mkdir(parents=True)
    wb=openpyxl.load_workbook(args.excel,data_only=True)
    source=args.excel.read_bytes(); source_sha=sha256_bytes(source)
    races=[]; errors=[]
    for name in wb.sheetnames:
        r,e=build_race(wb[name]); races.append(r); errors += [name+": "+x for x in e]
    batch={"schemaVersion":1,"releaseId":"2026-12-13-standalone-conversion-test",
      "source":{"fileName":args.excel.name,"sizeBytes":len(source),"sha256":source_sha},"races":races}
    raw=json.dumps(batch,ensure_ascii=False,separators=(",",":")).encode()
    gz=gzip.compress(raw,compresslevel=9,mtime=0); b64=base64.b64encode(gz).decode()
    chunks=[b64[i:i+25000] for i in range(0,len(b64),25000)]
    names=[f"20261213-standalone-part{i+1:02d}.b64" for i in range(len(chunks))]
    parts=[]
    for name,chunk in zip(names,chunks):
        data=chunk.encode(); (out/"parts"/name).write_bytes(data)
        parts.append({"fileName":name,"relativePath":"parts/"+name,"sizeBytes":len(data),
          "sha256":sha256_bytes(data),"gitBlobSha1":git_blob_sha(data)})
    index={"schemaVersion":1,"releaseId":batch["releaseId"],"races":[]}
    for x in races:
        r=x["race"]; index["races"].append({"id":r["id"],"date":r["date"],"dateLabel":r["date"],
          "venue":r["venue"],"raceNo":r["raceNumber"],"title":r["name"],
          "distance":f"{r['surface']}{r['distanceM']}m","classLabel":r["classLabel"],
          "status":"test-only","horseCount":r["fieldSize"],"startTime":r["startTime"],"fileParts":names})
    (out/"batch.json").write_bytes(raw); (out/"batch.json.gz").write_bytes(gz)
    (out/"index.json").write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding="utf-8")
    report={"status":"PASS" if not errors else "FAIL","source":{"fileName":args.excel.name,
      "sizeBytes":len(source),"sha256":source_sha,"sourceUploadedToGitHub":False},
      "raceCount":len(races),"horseCount":sum(len(x["horses"]) for x in races),
      "validationErrors":errors,"gzipSha256":sha256_bytes(gz),"jsonSha256":sha256_bytes(raw),"parts":parts}
    (out/"conversion-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    if errors: raise SystemExit("Conversion validation failed: "+str(errors))
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
