
# 29/11/2026

### objective 1:
* Make agent follow the todo plan

How success looks:
* Todo plan is created, agent followed it, and todo plan status got updated

How to do it:
* Ill add a hook to force the todos being the first tool called

Result:
* It worked!

Notes:
* To dos dissapear once they are fullfilled


### objective 2:

* Make scraping more useful

How success looks:
* We can extract destinations from wikipedia page

How:
* Replace web_fetch for crawl4ai + llm call tool

Status:
* Installed crawl4ai and have the code for the tool, i still need to make it a tool.

Result:


# 27/11/2026

did:
* Added webfetch to the agent. created two files for testing planning, one with an example from chatgpt and another one from codex

notes:
* web search scrapes the link and uses another llm call to make a question about it

to dos:
* i have not been able to use todos properly. Either it ignores it, or it creates a plan and then ignores it
    * will try to do exactly the examples in the strands repo
    * if there are none, example of copilot
    * no. ill create a hook
