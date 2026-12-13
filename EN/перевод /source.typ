#set page(margin: 2cm)
#set text(font: "Linux Libertine", size: 11pt)

*Published in: Proceedings of the 38th Pacific Asia Conference on Language, Information and Computation (PACLIC 2024)*

= How Good Is Synthetic Data for Social Media Texts?
== A Study on Fine-Tuning Low-Resource Language Models for Vietnamese

*Author: Luan Thanh Nguyen*
*Faculty of Information Science and Engineering, University of Information Technology, Ho Chi Minh City, Vietnam*

=== Abstract
Recent advancements in natural language processing (NLP) have demonstrated the remarkable performance of large language models (LLMs). Leveraging these LLMs to generate synthetic data has emerged as a promising solution to address the scarcity of training data for specific tasks, particularly in low-resource languages. However, LLMs often generate overly formal synthetic texts that do not accurately reproduce the informal nature of spoken language and social media texts, resulting in outputs that poorly represent human-generated content online. Furthermore, LLMs may be limited in generating data for tasks involving harmful content. In this research, we introduce LoSo, which utilizes LLMs to generate social media-like texts in low-resource language settings. Our approach aims to bridge the gap between synthetic and authentic human-generated text, making the output more representative of real-world online content. Additionally, we conduct thorough experiments and comparisons focusing on specific characteristics of social media tasks.

=== 1 Introduction
Social media data has gained significant attention in the NLP community due to its unique characteristics and potential applications in areas such as sentiment analysis, hate speech detection, and crisis management. However, the informal and noisy nature of social media text poses challenges for traditional NLP models trained on well-formed text sources. This has led to a growing interest in developing specialized models and techniques tailored for social media data processing. The data scarcity problem is amplified for low-resource languages, as large-scale annotation efforts are often hindered by the lack of resources and linguistic expertise. Consequently, many low-resource languages still need to be studied in the social media domain, limiting the development of robust NLP systems for these languages.

The rise of large language models (LLMs) has opened up new avenues for generating synthetic data, potentially alleviating the data shortage. However, these models are primarily pre-trained on formal text sources, such as books and websites, and may need help to capture the nuances and idiosyncrasies of social media language. As a result, LLM-based approaches for generating human-like textual data still need to improve in mimicking human behavior in expressing feelings and thoughts through texts.

This paper details experiments focused on synthetic data creation, empirically for Vietnamese, a language with limited resources. The key contributions of this work are as follows:
- First, we analyze the characteristics of benchmark datasets in the social media domain. This analysis is crucial for developing systems that can generate realistic, human-like data reflecting actual content on the internet.
- Second, we introduce LoSo, an AI-driven dataset creation system that combines large language models (LLMs) and small language models (SLMs) to generate synthetic social media texts. Our results show that LoSo produces AI-generated datasets comparable to human-annotated ones.
- Third, we conduct in-depth analyses regarding spoken text rate and hate speech percentage in both original and analysis. The obtained results give us an overview of critical factors that contribute to the distinction of social media data.

=== 2 Related Work
In the era of machine learning, data is the critical factor contributing to developing robust and high-performing models. However, obtaining high-quality labeled data can be challenging, especially for low-resource languages and domains such as social media text. Researchers have explored various approaches for generating synthetic data to deal with this issue.

==== 2.1 Traditional Data Augmentation Approaches
Traditional data augmentation techniques in natural language processing (NLP) involve transforming existing text data through back-translation, token manipulation, and rule-based perturbations. These techniques can increase the size and diversity of training datasets. However, they often need help capturing the nuances and complexities of social media language, characterized by informal tone, slang, and misspellings.

==== 2.2 Using Small Language Models
An alternative approach involves using small language models (SLMs) to generate labeled data automatically. In this method, an SLM is first fine-tuned on a subset of human-labeled data for a specific task, such as text classification or named entity recognition. The fine-tuned SLM is then used to classify unlabeled text data, effectively generating labeled synthetic data. While this approach can be more efficient than manual annotation, it still requires some initial human-labeled data for fine-tuning, and the performance of the SLM may limit the quality of the synthetic data.

==== 2.3 Using Large Language Models
The release of large language models, for example, GPT-3 and LLaMA, has opened new possibilities for synthetic data generation. LLMs can be used as labelers by fine-tuning them on a small set of labeled data, similar to the SLM approach. However, this can be expensive in computation due to the large size of LLMs.

Alternatively, LLMs can be used as generators to create synthetic text data from scratch. This approach leverages the LLM’s ability to generate coherent and diverse text samples based on prompts or conditioning. While LLMs have shown impressive text generation capabilities, their outputs may still need to include the distinctive characteristics of social media language when directly applied to this domain, as they are primarily trained on formal text sources.

=== 3 Methodology
The LoSo system consists of two main components: an LLM for generating initial text drafts and an SLM for refining and filtering these drafts to enhance alignment with social media data characteristics. By leveraging the complementary capabilities of these two models, LoSo aims to produce synthetic data that is diverse and reflective of the target domain.

==== 3.1 LoSo: An End-to-End Synthetic Data Generation System
LoSo is a specialized end-to-end synthetic data generation system for text-based social media tasks. It comprises two primary components, targeting to generate and label data, culminating in a high-fidelity AI-generated dataset.

===== 3.1.1 LLM-based Generator
The LLM-based Generator is the core of our system, tasked with creating synthetic text tailored to specific domains and labels. By harnessing the capabilities of LLMs, it produces human-like text samples guided by a clearly crafted prompt structure. This structure ensures that the generated text aligns with the target domain, adheres to label criteria, and emulates real-world linguistic diversity.

The proposed prompt structure consists of five main components designed to effectively guide a large language model in generating high-quality, domain-specific text data:
1. Role Assignment: Defines the model’s assumed role or perspective for generating text, ensuring it aligns with the task or domain.
2. Label Definition: Clearly outlines criteria defining the target label or category for generated text, crucial for accuracy.
3. Important Notes: Provides guidelines and constraints for generating text, ensuring diversity, style, and avoiding biases.
4. Few-shot Examples: Representative examples illustrating desired characteristics, helping the model understand patterns and content.
5. Generated Data Format: Specifies the required format for presenting generated text data, ensuring consistency and structure.

===== 3.1.2 SLM-based Labeler
The SLM-based Labeler component in our LoSo system serves as an AI-driven classifier that assigns more accurate labels to the generated data, thereby enhancing the quality and relevance of the synthetic dataset. By leveraging the inherent strengths of SLMs, which are adept at capturing domain-specific nuances and linguistic patterns, we aim to improve the accuracy of labeling while maintaining computational efficiency.

The effectiveness of using an SLM as a classifier lies in its ability to learn from a limited amount of in-domain data. Unlike their larger counterparts, SLMs show great ability in the fine-tuning stage on task-specific datasets, allowing them to develop a focused understanding of the target domain. This specialization enables the SLM-based Labeler to discern subtle differences between classes and assign more precise labels.

=== 3.2 Social Media Text Classification Evaluation Benchmark
To assess LoSo’s efficacy, we utilize a comprehensive benchmark comprising three Vietnamese social media datasets. These datasets encapsulate diverse task complexities, label distributions, and linguistic characteristics.

- *Sentiment Analysis.* The VLSP-SA dataset evaluates sentiment analysis models for Vietnamese text using user reviews about technological devices. It categorizes 5,100 sentences into positive, neutral, and negative sentiments. These reviews offer concise opinions on specific objects, providing a practical context for sentiment analysis tasks.
- *Emotion Recognition.* The VSMEC facilitates emotion recognition in Vietnamese social media text. It features annotated posts categorized into emotions such as joy, sadness, anger, fear, and surprise. This dataset serves as a valuable resource for developing and assessing models to understand and classify emotions expressed in Vietnamese social media content.
- *Hate Speech Detection.* The ViHSD dataset focuses on detecting hate speech in Vietnamese social media. It includes annotated comments and posts, identifying offensive language and more severe forms of hate speech directed towards individuals or groups based on attributes like race, gender, or religion. This dataset is essential for creating automated systems that can identify and mitigate hate speech, promoting a safer and more inclusive digital environment.

=== 4 Conclusions
This study introduces LoSo, a potential system for generating synthetic data to enhance social media text classification in Vietnamese, a low-resource language. LoSo combines large language models (LLMs) for text generation and small language models (SLMs) for labeling, effectively mitigating data scarcity while capturing social media language nuances. Experiments on Vietnamese datasets demonstrate that LoSo-generated data achieves performance levels comparable to human-annotated data in sentiment analysis and emotion recognition tasks.

However, the analysis reveals challenges: LLMs tend to produce more formal language than authentic social media text, impacting model performance on real-world data. Moreover, LLMs can inadvertently amplify hate speech when trained on datasets with high hate content. These findings underscore the need for balancing informal language accuracy with semantic fidelity in synthetic data creation, particularly in addressing sensitive issues like hate speech.
