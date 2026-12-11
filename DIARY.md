

# 11/12/2026

### Pending
* Investigate more how to make the best out of langfuse for tracing!
* Add the skills package Robin suggested me. Check if it covers creation of tests.
* Continue reading the strands doc to make my agent more complete

### Objective 1:

* Learn everything Langfuse has to offer & add code here when needed

Result:
*  Learn how to add metadata to traces with a decorator


Future work:
* Add the skills package Robin suggested me. Check if it covers creation of tests.
* Continue reading the strands doc to make my agent more complete* Change code to be able to interact with the agent like in a conversation
* Learn how to in the dashboard:
    * You can monitor usage, cost, and latency super easy with the given dashboards!
    * You can classify traces by topic!
    * You can create alerts for sudden cost spikes, quality drops, latency changes, or other important changes.
    * All of this watching videos of official site. Otherwise it would take me a long time and I wont see progress.




# 09/12/2026

### Objective 1:

* Visualize my v2 agent from langfuse

Result:
*  It worked like a charm!

Future work:
* Investigate more how to make the best out of langfuse for tracing!
* Add the skills package Robin suggested me. Check if it covers creation of tests.
* Continue reading the strands doc to make my agent more complete



# 07/12/2026

### Objective 1:

* Setup langfuse to track my v2 agent

Result:
* Langfuse setup properly. 

Future work:
* Use it to track my v2 agent



# 04/12/2026

### Objective 1:

* I was able to use use its own knowledge instead of tools. This resulted in having a single llm call. I next will create a v2 script to try to try the architecture of an orchestrator calling sub agents to complete each to do task.

Result:
* Works just as I wanted. One llm call per to do task, and following the plan. Awesome!! :D

Future work:
* Once I succeed, I would like to set tracing with langfuse to monitor easier the flow (langfuse setup seemed way easier than mlflow)



# 02/12/2026

### Objective 1:

* Make agent follow the todo plan but using its own knowledge instead of using tools (currently, it only tries the webfetch tool, and if it does not work, it says it does not know.)

Result:
* I was able to use use its own knowledge instead of tools. 
* I forced the agent to create todo plan before any tool or model call
* I forced the agent to not provide any output to the user until all the todos in the list are set to complete.

Future work:
* I was able to use use its own knowledge instead of tools. This resulted in having a single llm call. I was not able to make multiple llm calls, one for each todo task. Probably I need a better architecture for that. I next will create a v2 script to try to try the architecture of an orchestrator calling sub agents to complete each to do task.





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
* Will not do this as it will take extra time that is not related purely on learning agents.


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
