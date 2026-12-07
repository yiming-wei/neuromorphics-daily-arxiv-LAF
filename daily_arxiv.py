import datetime
import json
import arxiv
import os
import re
from collections import OrderedDict


def get_authors(authors, first_author = False):
    output = str()
    if first_author == False:
        output = ", ".join(str(author) for author in authors)
    else:
        output = authors[0]
    return output
def sort_papers(papers):
    output = dict()
    keys = list(papers.keys())
    keys.sort(reverse=True)
    for key in keys:
        output[key] = papers[key]
    return output    

# Use one client for all topics so arXiv request pacing applies across searches.
def get_daily_papers(topic, query="SNN", max_results=2, *, client=None):
    if client is None:
        client = arxiv.Client(page_size=100)
    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.SubmittedDate,
    )
    content = {}
    content_to_web = {}
    for result in client.results(search):
        paper_id = result.get_short_id()
        paper_key = re.sub(r"v[0-9]+$", "", paper_id)
        title = " ".join(result.title.split()).replace("|", "&#124;")
        author = str(get_authors(result.authors, first_author=True)) if result.authors else "Unknown"
        url = result.entry_id
        updated = result.updated.date()
        # The retired Papers with Code endpoint must not gate paper collection.
        # Existing code links are retained when we merge this row into the archive.
        content[paper_key] = f"|**{updated}**|**{title}**|{author} et.al.|[{paper_id}]({url})|null|\n"
        content_to_web[paper_key] = f"- {updated}, **{title}**, {author} et.al., Paper: [{url}]({url})\n"
    return {topic: content}, {topic: content_to_web}


def retain_code_link(previous, current):
    if previous and isinstance(current, str) and current.endswith("|null|\n"):
        old_columns = previous.rstrip().rsplit("|", 2)
        if len(old_columns) == 3 and old_columns[-1] == "":
            code = old_columns[-2].strip()
            if "](" in code:
                return current.removesuffix("|null|\n") + f"|{code}|\n"
    return current


def update_json_file(filename, data_all):
    # 1. add old content
    if not os.path.exists(filename):
        with open(filename, "w") as f:
            json.dump({}, f)

    with open(filename, "r") as f:
        content = f.read()
        old_data = json.loads(content) if content else {}

    # 2. Get current keyword order (for sorting + as keyword filter)
    keyword_order = []
    keyword_set = set()
    for data in data_all:
        for keyword in data.keys():
            if keyword not in keyword_set:
                keyword_order.append(keyword)
                keyword_set.add(keyword)

    # 3. Update data: keep only the content of the current keywords (exclude the old ones)
    updated_data = OrderedDict()
    for keyword in keyword_order:
        # Merge the content of this keyword in the old data (if any) + new data
        merged_papers = old_data.get(keyword, {}).copy()
        for data in data_all:
            if keyword in data:
                for paper_id, row in data[keyword].items():
                    merged_papers[paper_id] = retain_code_link(merged_papers.get(paper_id), row)
        updated_data[keyword] = merged_papers

    # 4. Write to JSON file (save sequentially)
    with open(filename, "w") as f:
        json.dump(updated_data, f, indent=2)



    
def json_to_md(filename,md_filename,
               to_web = False, 
               use_title = True, 
               use_tc = True,
               show_badge = False):
    """
    @param filename: str
    @param md_filename: str
    @return None
    """
    
    DateNow = datetime.date.today()
    DateNow = str(DateNow)
    DateNow = DateNow.replace('-','.')
    
    with open(filename,"r") as f:
        content = f.read()
        if not content:
            data = {}
        else:
            data = json.loads(content)

    # clean README.md if daily already exist else create it
    with open(md_filename,"w+") as f:
        pass

    # write data into README.md
    with open(md_filename,"a+") as f:

        if (use_title == True) and (to_web == True):
            f.write("---\n" + "layout: default\n" + "---\n\n")
        
        if show_badge == True:
            f.write(f"[![Contributors][contributors-shield]][contributors-url]\n")
            f.write(f"[![Forks][forks-shield]][forks-url]\n")
            f.write(f"[![Stargazers][stars-shield]][stars-url]\n")
            f.write(f"[![Issues][issues-shield]][issues-url]\n\n")    
                
        if use_title == True:
            f.write("## Updated on " + DateNow + "\n\n")
        else:
            f.write("> Updated on " + DateNow + "\n\n")
        
        #Add: table of contents
        if use_tc == True:
            f.write("<details>\n")
            f.write("  <summary>Table of Contents</summary>\n")
            f.write("  <ol>\n")
            for keyword in data.keys():
                day_content = data[keyword]
                if not day_content:
                    continue
                kw = keyword.replace(' ','-')      
                f.write(f"    <li><a href=#{kw}>{keyword}</a></li>\n")
            f.write("  </ol>\n")
            f.write("</details>\n\n")
        
        for keyword in data.keys():
            day_content = data[keyword]
            if not day_content:
                continue
            # the head of each part
            f.write(f"## {keyword}\n\n")

            if use_title == True :
                if to_web == False:
                    f.write("|Publish Date|Title|Authors|PDF|Code|\n" + "|---|---|---|---|---|\n")
                else:
                    f.write("| Publish Date | Title | Authors | PDF | Code |\n")
                    f.write("|:---------|:-----------------------|:---------|:------|:------|\n")

            # sort papers by date
            day_content = sort_papers(day_content)
        
            for _,v in day_content.items():
                if v is not None:
                    f.write(v)

            f.write(f"\n")
            
            #Add: back to top
            top_info = f"#Updated on {DateNow}"
            top_info = top_info.replace(' ','-').replace('.','')
            f.write(f"<p align=right>(<a href={top_info}>back to top</a>)</p>\n\n")
        
        if show_badge == True:
            f.write(f"[contributors-shield]: https://img.shields.io/github/contributors/SpikingChen/snn-arxiv-daily.svg?style=for-the-badge\n")
            f.write(f"[contributors-url]: https://github.com/SpikingChen/snn-arxiv-daily/graphs/contributors\n")
            f.write(f"[forks-shield]: https://img.shields.io/github/forks/SpikingChen/snn-arxiv-daily.svg?style=for-the-badge\n")
            f.write(f"[forks-url]: https://github.com/SpikingChen/snn-arxiv-daily/network/members\n")
            f.write(f"[stars-shield]: https://img.shields.io/github/stars/SpikingChen/snn-arxiv-daily.svg?style=for-the-badge\n")
            f.write(f"[stars-url]: https://github.com/SpikingChen/snn-arxiv-daily/stargazers\n")
            f.write(f"[issues-shield]: https://img.shields.io/github/issues/SpikingChen/snn-arxiv-daily.svg?style=for-the-badge\n")
            f.write(f"[issues-url]: https://github.com/SpikingChen/snn-arxiv-daily/issues\n\n")
                
    print("finished")        

 

TOPICS = {
    "Neuromorphics - Spintronics": '"Neuromorphic" AND "spintronics"',
    "Spintronics - Circuit": '"Spintronics" AND "Circuit"',
    "Neuromorphics - Spin diode": '"Neuromorphic" AND "Spin diode"',
    "Neuromorphics - Online Learning": '"Neuromorphic" AND "Online learning"',
    "Spintronics - RF": '"Spintronics" AND "RF"',
    "Neuromorphics - FPGA": '"Neuromorphic" AND "FPGA"',
}
MAX_RESULTS = 100


def main():
    client = arxiv.Client(page_size=MAX_RESULTS)
    collected = []
    for topic, query in TOPICS.items():
        data, _ = get_daily_papers(topic, query, MAX_RESULTS, client=client)
        print(f"{topic}: {len(data[topic])} papers")
        collected.append(data)

    if not any(papers for result in collected for papers in result.values()):
        raise RuntimeError("arXiv returned no papers across all topics; archive not updated")

    json_file = "neuromorphic-arxiv-daily.json"
    update_json_file(json_file, collected)
    json_to_md(json_file, "README.md")


if __name__ == "__main__":
    main()
