---
tan-slug: a18594af
---

## Institutions - to read about and understand

- Alan Turing Institute
- i.AI (UK government)
- Cybersecurity and resilience bill
- NHS modernisation bill (single patient record)
- Kanishka Narayan - The AI minister - <https://www.gov.uk/government/people/kanishka-narayan>
- National Data Library
- AI Research Resource (AIRR)
- AI Security Institute (AISI)
- BBC Charter renewal, Matt Brittin
- Also, summarise entities from UK to invest £100m in 'world first' AI Biosecurity Lab - <https://www.bbc.co.uk/news/articles/cqdjv8xllvyyo>

## Technical

- Qwen2.5-instruct
- Build a * books
- LT hardware article LLMs to try
- Answer hardware question
- Email Hurst
- Email Duncan (after watching video)

## NHS notes

Previous attempts:

- National Programme for IT in 2002, which collapsed 11 years later having cost £11B
- care.data collapsed in 2014
- NHS Spine - open source
- Palantir Foundry
- Palantir Federated Data Platform

The plan:

- Join up the data
- Use this data to address inefficiencies through apps
- Provide a research platform to discover new opportunities (operational and clinical)

- NHSX
- Individual trusts e.g. NHS Greater Manchester have built their own systems

What if the system was fully integrated? How big would it be? Parallels with systems people know. Get some concept for the sizes and type of use.

## DS&AI - notes

- 12a Deep Learning - from linear regression to NN, use JC Smiling idea, leading to deforestation data
- 12b Generative AI - LLMs
- These will depend on Unit 8
- Widrow-Hoff - for 12a

To investigate:

- Create 3 AI examples
- What can run on a Pi5?

## Models

Only looking at open-weight models trained in the UK ("Sovereign").

### Lizzy model from Flower Labs

- <https://flower.ai/docs/model/lizzy-7b.html>
- <https://huggingface.co/flwrlabs/Lizzy-7B-GGUF>

Architecture:

- 7B weights
- 4.5G downloaded (with Q4_K_M quantisation)
- 32-layer decoder-only transformer with long-context support, 32 attention heads, sliding/local attention behaviour, custom chat/control tokens

Training:

- Pre-training on large-scale public text, document, code, math, and encyclopaedic corpora
- Supervised fine-tuning on instruction-following, dialogue, reasoning, and tool-use examples
- Direct preference optimisation for helpfulness, style, and answer quality
- Reinforcement learning with verifiable rewards for targeted behavioural refinement

*The llama.cpp libraries do not yet contain the Lizzy architecture, requiring extra compile/build steps. Best avoid the complication for now. Also, a little on the large size (e.g. if MacMini at school has only 16G).*

### BritLLM model from UCL

- <https://llm.org.uk/>
- <https://huggingface.co/NikolayKozloff/britllm-3b-v0.1-Q8_0-GGUF>
- Only pre-trained, ready for fine-tuning.

Architecture:

- 3B weights
- Download size to confirm (Q8 quantisation)

### Other models to research

- Civo: <https://www.civo.com/blog/uks-first-sovereign-llms-locai-labs>
- Alan Turing: <https://www.turing.ac.uk/blog/why-we-still-need-small-language-models-even-age-frontier-ai>
- Really small (test default by HF): <https://huggingface.co/distilbert/distilbert-base-uncased-finetuned-sst-2-english>

### AI courses

- <https://code.org> Code AI
- That exam board A level
- Pearson example EPQ

## Tim Plan

- Read Generative source doc.
- Read DNN source doc.
- Remind myself of scope of my Experiments with LLM doc.
- Reverse engineer JC html file.
- Start 5 markdown docs for the 5 Projects. Template from DS project outlines.
- Identify missing Orange components and software.
- Identify data sources (if required).
- Outline course structure.

With Orange, create an exercise to:

- pre-train a generative model. Base on example LT uses of BabyGPT and Harry Potter text.
- fine-tune (RL), like my E for LLMs doc.

Group A for the generalists, and Group B for the specialists (who know how to code in Python):

- A1: MNIST digit classification (I ran a final-year undergraduate project along these lines in 2018 or 2019)
- A2: Cloud image classification
- A3: Running a local Turing Test.
- B1: Quantisation comparison (which could be extended to think about how energy storage would decrease with greater quantisation)
- B2: Language-model failure and confidence.

In terms of Orange components, we need a standard NN:

- A1 - standard NN, with exploration of features. Or even reverse engineer features back out of the NN.
- A2 - ditto
- A3 - needs a local generative model. Limit to a particular domain. Maybe fine-tune to that domain. In Orange?
- B1 - fine-tune to create failure and control confidence level

Questions:

- Does Orange support convolutional NN?

To make:

- An Orange image feature extraction widget, since Orange does not support convolutional NN (and not sure we should go there anyway). Then use for both clouds and digits, observing different features needed. Good for general purpose exploration. This also continues JC approach of rectangle feature selection for faces. Maybe create exercise which uses rectangles?
- Tokenising?
- Pre-training NN (what kind?)
- Fine-tuning NN (what kind?)
- Image feature extraction (so can then use normal MLP)

- Fine-tuning conceptually on a simple model is one thing.
- Fine-tuning a GPT model goes up a level to showing how to USE.
- Use "Orange3-Text" with Turing test - use on human and LLM-generated text.
- Connect phone and use developer mode from Mac to view console
- Test on a different page first!
- Link somehow with: <https://ox.eu-west.catalog.canvaslms.com/browse/computer-science/courses/making-ai-work-for-you>

## Brian Schofield

Started supporting Lionel a few months ago. His background - AI, medical, Cyber, education.

LT goal: an A level in AI. Also bigger education initiatives I can't talk about yet.

- RPF pilot
- Explain why EPQ
- 5 schools and around 150 students
- DS slant
- MAC mini loan

Questions:

- What are the challenges?
- Teacher support needed?
- Student interest (in building AI, not just using it).
- How many?
- How complex? STEM only?
- What kinds of AI projects do students do now?
- Purpose of the AI role?
- Can I help?
- Help support students

## Next

- Make Orange and Python library more robust and polished. Exercise it.
- Create text for 12a/12b units
- Slides for Mossbourne visit
- Will RPF publish the 12a/12b units?

Questions for the students:

- Technical level
- What most like about the course
- What find less clear or just less interesting
- What hardware do they have access to?
- What do they most need?

## Mossbourne 6th form Visit on 2nd December

**13:00** - RPF arrival (I believe Lionel may be arriving later due to commitments earlier in the day)

**13:15** - Beginning of session. I would like some time to introduce you to the students and to remind them of the nature of the programme.

**13:20 - 15:15** - Students will be completing that unit of work - if you would like to ask them questions this can be done within the room with no problem. You can also take them out of the room to the neighbouring library area if you would like longer discussions - please let me know if this is the case as I will need to make sure another staff member is on hand for safeguarding reasons.

**15:15 -** James Dilley (EPQ coordinator) will come down and will be happy to discuss any EPQ related questions.

## EPQ People

RPF:

- Duncan Maidens - project lead
- Diane Dowling - boss
- Gary Coxhead - team
- Megan Brown - team
- Rob Ettridge - team, and teacher who has supported EPQ

Other:

- Zoe Hastings - PhD student from Cambridge, also reviewing material

Mossbourne school:

- George Vallis - STEM teacher and main contact
- James Dilley - arts/humanities and EPQ coordinator
- Lord Hampton (John(nie) Pakington) - D&T teacher

Rob

## TODO - EPQ material

- Check working on mobile and touch screen
- Use Google's new Modern Web Development skill
- Change to one-line per sentence for better diffs.

## TODO - read

- TechFirst (awarded to RPF)
- Experience AI (Google+RPF initiative for 13/14 year olds).
- BCS GCSE computing for 2019

## TODO - software

- How powerful is Scratch?
- Browser only environments - maybe make bespoke js lab for each experiment.
- <https://colab.research.google.com/github/tensorflow/docs/blob/master/site/en/tutorials/keras/classification.ipynb>
- <https://www.tensorflow.org/js>
- <https://share.gemini.google/SOsgq9mlqXOu>
- <https://www.mysterycodesociety.com/blog/uk-computing-gcse-reform-ai-curriculum-2026/>
- <https://share.google/EotukDp0kG2gJ49lI>
