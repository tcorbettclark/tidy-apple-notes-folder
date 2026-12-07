---
tan-slug: 168cfca4
---

Different: how AI works vs explaining an answer

We can understand a maths proof without understanding how it was created;

Or how the mind of mathematician(s) work.

Transparent evidence.

Explanation vs interpretable

![](../images/07b XAI/1-17f89e21.png)

Feature attribution - wiggle a feature

Instance attribution - remove data to see how important it was

Influential attributes

Counter factual - change to input which changes prediction

Abductive reasoning (plausible explanation of particular instance, in contrast to deductive reasoning - verified explanation of particular instance; and inductive reasoning - inferring general principles/conclusions which apply to many situations.

“A entails B”

Deductive means given A, we conclude B definitely.

Abductive means given B, we believe A as most likely.

Inductive means following instances of A and B, we infer “A entails B”

Explanatory *interactions* - I.e. interactions necessary to provide an explanation to the user

![](../images/07b XAI/2-350b0cbd.png)

But do people care about inner workings?

Will people trust if the inner workings are explained?

Do people need to understand inner workings in order to trust it?

People trust cars to get them from A to B without understanding inner workings. Where did this trust come from?

Do explanations promote trust?

Explanations do other things, like provide an inference model, indicate edges and therefore which edges are at risk of being breached.

Trust comes from repeated interactions. It is about experience and confidence. It is about making a person feel that they won’t be surprised from future interactions.

Trust is earned.

Catalogue explanations. And how they are communicated - transferred into humans

- how do cars work? Many people know how to drive a car, and would say that means they understand cars. Engineers would have different perspective, and physicists another. A hierarchy? Or at least, different levels
- How do gases work? Atomic explanation and thermodynamic one.
- How do logs work? How they behave? How they are created.
- Music. Performers vs composers. Also suggests a boundary question.

Scope, depth/level, specialist/technical.

Domain specific languages help explain/instruct in a precise way.

Maths. Change of representation changes the nature of the explanation. Simple geometry, complex numbers, vectors, provide different representations which explain in different ways, with variable amount of up-front mechanism to support an explanation.

Explanation is not just a challenge of extraction; it is also a challenge of transfer.

What data did you use?

Are you sure it is not something else?

What would it take for me to get a different decision?

How certain are you?

How did you make that decision?

Why did you make that decision?

When do you succeed?

When do you fail?

When can I trust you?

How do I correct an error?

What happens before you make a decision?

https://onlinelibrary.wiley.com/doi/10.1002/aaai.12184

How something behaves vs why it behaves like that. Dennett intentional stance etc?

Title- explaining explaining

Is teaching different from explaining? You teach a framework in which explanations can be articulated?

Why explain?

Increase confidence in use

Understand deficiencies and cases when model might fail, either from adversarial or genuine future inputs

Try to detect (and correct) from biases in data and/or model

Find which inputs are causal inputs, not just inputs correlated with other causal inputs

Only some of these desires for explanation incur trade-offs between prediction performance vs transparency. Some increase prediction performance (although perhaps in a wider sense than only the function being optimised).

Separate from transmitting an explanation, either within a taught framework or an implicit worldly framework, is the question of how reasoning is structured. What are the forms of reasoning?

Data privacy?

Model confidentiality?

Models which are transparent by design, vs extraction approaches which exploit internals, and extraction approaches which are model agnostic.

Metrics of explain ability

In software, there is the idea of security by design, privacy by design. In AI, is there a concept of explainability by design? Up-front vs retrofitting. Is it necessarily between to build it in “by design”?

“Making sense of AI explanations”

Much less interested in connecting with other research, but in creating a cohesive framework for me. This is about areas of interest for further research *by me*. This is about where I am up to, how I think about it, and where I want to go next. To be frank: I’m sharing only because it is easy to share, not because I expect anyone else to read it. But there is an intellectual honesty which emerges from undertaking the discipline of writing it down *as if* someone else will read it. It’s the last step in the 3 phases of understanding: reading, doing, and teaching. Writing is a form of imaginary teaching.

“A better explanation of explanations”.

Interpretability vs Explainability.

Interpretable is a passive property of how much a model makes sense to a human observer.

Explainability is an active interface between model and human, providing humans with an accurate proxy for what the model might do in a real or hypothetical future.

A model can be explained, but interpretability is a function of how the model is designed.

Not sure how helpful it is to get bogged down by terminology. Aren’t the concepts more important?

Understand function. Understand internal working. Understand future behaviour. Understand potential failure. Understand safe scope of use.

Understanding a model. Understanding a model’s decision.

XAI adds the “audience” to the topic of interpretability.

Is the form of explanation “domain invariant”?

See [Theories of Explanation | Internet Encyclopedia of Philosophy](https://iep.utm.edu/explanat/)

Explanation is a means to understanding.

Information metrics. Relatable to explanation metrics? Can we construct an “explanation rating score”? Perhaps performed by humans, so that we can measure how good an explanation is to different audiences?

Complexity / simplicity. Complex things are harder to explain; they challenge the “explanation mechanism”. Simple things are easier to explain; weak explanations still work, perhaps because humans interpolate over / fix up / forgive the weakness.

In a “theory of explanations”, we will need some concepts - some nouns - to provide structure on which to articulate explanations. What are the possible concepts?

What role does naming things have in explanation? Perhaps naming things is about “framework design”. It’s not possible to explain things without nouns. Things, interactions, types of things, types of interactions etc.

Ironic given that in field of XAI, we haven’t agreed a set of nouns!!!

Characterise model behaviour in a neighbourhood. Find how it might change, and whether it is overly sensitive.

different types of explanation such as teleological, functional, reductive, psychological, and historical

How does X work?

Car

Violin

Logarithms

How do I use?

TV remote

Car

Logarithms

Why is X like it is?

Sky blue

Logarithms

Explaining need not break things down into smaller parts (atoms).

Some behaviours are emergent or macro

Dimensions of understanding AI output:

- **Intervention**: why certain actions are better than others (“what-if”)
- **Consequence**: impact on metrics (KPIs) of alternate actions paths
- **Counterfactuals**: evaluate alternatives to the current factual state
- **Confounders**: identify irrelevant, misleading or unknown influences
- **Prescriptions**: interrelated actions (pathways) to a desired outcome
- **Explanations**: how and why a prediction or outcome was generated
- **Interrogations**: infuse human knowledge, policy, and constraints

Want greater **trust**, **explainability**, and **transparency**.

Want to understand and remove **bias**.

Example of causal questions we want answered when provided by a machine:

- **Marketing**: what is the best mix of tactics, spend, and offers?
- **Customer Churn**: why are we losing clients in certain regional markets?
- **Pricing**: how do we best configure an elastic pricing model?
- **Supply chain**: what are root causes of inefficiencies and how do we fix?
- **Manufacturing**: is inventory management a source of product failures?
- **Legal Strategy**: what is the most legally sound mix of cited case law?
- **Financial**: how will various fed rate cut strategies impact the S&ampP 500?
- **HR**: how does various retail store staffing model impact revenue?
- **Regulatory**: explain why we made more risky investments?

What = correlating variables across a dataset, identify patterns, associations, anomalies.

How = identify influential factors, conditions, pathways to an outcome.

Why = why it happened, what can be done to change things, and consequences of various interventions

(Not convinced!)

—

Predicting is not explaining

e.g. statistical data model predicts

e.g. predicting person not cut in half, even though we don’t know how the trick was done

Testability is not sufficient

e.g. if the theory can be infinitely adjusted to fit any new facts

A good explanation only includes necessary details, with no room for arbitrary variances

Reach is a great sign of good explanation

What does an explanation of an emergent phenomenon look like?

Flock of birds, financial market crashes, turbulent flow

An explanation cannot take into account all the details of the world.

It must be insensitive to “little” detail, and super-sensitive to what is involved in the explanation.

===>>> This places a constraint on what type of explanations we can have.

E.g. Flat earth vs spherical earth. Clearly neither can be true, strictly, due to mountains and valleys etc.

Good ideas are rare. By definition, these are noted for their “spark”, “insight”, and way of thinking which has not come before.

An explanation of an event should not be a function of the distribution of the event occurring.

Which are easier to explain - frequent or infrequent? Or is this not a good question?

Role of instruments in explanations (and scientific discovery)

They are like an inverse conjuring trick - they make us see what is really there

They distance us physically further from reality, but mentally closer.

Ancient explanations were anthropomorphic/centric - due to spirits/gods/etc.

By using anthropocentric language to talk about AI, are we heading for a poor explanation?

Or by being anthropocentric, are we also stimulating research in that direction? Do we want AI to be human-like? Or do we want a better kind of intelligence, perhaps one which complements human intelligence.

This is a difference between technologists looking to make money (e.g. by creating human-like interfaces for humans), vs researches who want to explain intelligence (artificial and natural).

Do we want intelligence to have intention? (Daniel Dennett style).

### Types of explanation

How - overall representation of the model e.g. decision boundaries.

Why - explain a single prediction

Why not - explain differences between model prediction and user expectation

What if - explore different algorithmic and training data changes, manipulation of inputs, or changes to model parameters.

How to - what changes to input or model would produce desired change in prediction.

What else - other inputs which generate same prediction

What is the Design Goal of an explanation? How do we Measure success?

Analogy and metaphor are compact descriptions

Emergence types:

- knowledge-in: properties from complex structure, complex inputs, or complex environment

- knowledge-out: properties from simple homogeneous components

Capabilities e.g. a calculator has capabilities

Intelligence - do more with less: find ways to apply/use smaller number of ideas to wider range of areas.

i.e. names, relationships, structures, metaphors.

An amplification of the idea

A compression of the environment

Some LLM emergence is due to a discontinuous metric
