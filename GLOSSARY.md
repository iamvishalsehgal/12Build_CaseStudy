# Document Classification

This context assigns construction-project documents to one primary category for reusable service consumers.

## Language

**Document**:
A construction-project file identified by its metadata and addressable by a URL.

**Document Category**:
One mutually exclusive primary classification assigned to a successfully processed **Document**. The API identifiers are: quote, drawing, specification, bill_of_quantities, contract, and other.

**Other**:
The **Document Category** for a document whose primary purpose genuinely falls outside the five named categories.

**Ambiguous Document**:
A state of uncertainty for a successfully processed **Document** whose evidence does not support a reliable primary category. It is not a seventh **Document Category**.

**Classification Status**:
The outcome of processing a **Document**: classified or ambiguous. Classified has a **Document Category**; ambiguous has no assigned **Document Category**.

**Confidence**:
A 0.0–1.0 score representing the strongest candidate category's strength under the selected classification method. It is not necessarily a calibrated probability and may be null when the method cannot produce a meaningful score. For an ambiguous result, the score represents the strongest candidate even though no category is assigned.

**Processing Error**:
An inability to retrieve, inspect, or extract a **Document**; it is separate from classification and is not a **Document Category**.
