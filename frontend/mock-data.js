/* Mock 演示数据：无后端或 ?mock=1 时使用 */
window.MOCK = {
  health: { status: "ok", index_loaded: true, paper_count: 5, chunk_count: 320, mode: "offline" },
  papers: [
    { paper_id: "dpr", title: "Dense Passage Retrieval for Open-Domain Question Answering", year: 2020, page_count: 12, chunk_count: 60, indexed: true },
    { paper_id: "fid", title: "Leveraging Passage Retrieval with Generative Models", year: 2021, page_count: 10, chunk_count: 52, indexed: true },
    { paper_id: "rag", title: "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks", year: 2020, page_count: 19, chunk_count: 88, indexed: true },
    { paper_id: "realm", title: "REALM: Retrieval-Augmented Language Model Pre-Training", year: 2020, page_count: 16, chunk_count: 70, indexed: true },
    { paper_id: "atlas", title: "Atlas: Few-shot Learning with Retrieval Augmented Language Models", year: 2022, page_count: 30, chunk_count: 50, indexed: true }
  ],
  qa: {
    ok: true,
    data: {
      answer: "根据《DPR》第 4 页：We use the Natural Questions, TriviaQA, WebQuestions and CuratedTREC datasets for training and evaluation. [dpr:p4:c1]",
      citations: [
        { paper_id: "dpr", paper_name: "DPR", page: 4, chunk_id: "dpr:p4:c1", snippet: "We use the Natural Questions, TriviaQA, WebQuestions and CuratedTREC datasets..." }
      ]
    },
    trace_id: "mock-qa-0001"
  },
  card: {
    ok: true,
    data: {
      paper_id: "dpr",
      research_question: "How to build dense retrieval for open-domain question answering?",
      method: "A dual-encoder dense passage retriever trained with in-batch negatives.",
      data: "Natural Questions, TriviaQA, WebQuestions, CuratedTREC.",
      main_findings: "DPR outperforms BM25 and improves end-to-end QA accuracy.",
      limitations: "Depends on large training data; retrieval latency overhead.",
      evidence: {
        research_question: [{ paper_id: "dpr", paper_name: "DPR", page: 1, chunk_id: "dpr:p1:c0", snippet: "..." }],
        method: [{ paper_id: "dpr", paper_name: "DPR", page: 3, chunk_id: "dpr:p3:c0", snippet: "..." }],
        data: [{ paper_id: "dpr", paper_name: "DPR", page: 4, chunk_id: "dpr:p4:c1", snippet: "..." }],
        main_findings: [{ paper_id: "dpr", paper_name: "DPR", page: 6, chunk_id: "dpr:p6:c0", snippet: "..." }],
        limitations: [{ paper_id: "dpr", paper_name: "DPR", page: 9, chunk_id: "dpr:p9:c0", snippet: "..." }]
      }
    },
    trace_id: "mock-card-0001"
  },
  compare: {
    ok: true,
    data: {
      papers: ["dpr", "fid", "rag"],
      dimensions: ["方法", "数据集", "评价指标", "主要结论", "局限"],
      cells: [
        [
          { dimension: "方法", paper_id: "dpr", text: "Dual-encoder dense retriever.", source: { paper_id: "dpr", paper_name: "DPR", page: 3, chunk_id: "dpr:p3:c0", snippet: "..." } },
          { dimension: "方法", paper_id: "fid", text: "Fusion-in-Decoder generative reader.", source: { paper_id: "fid", paper_name: "FiD", page: 2, chunk_id: "fid:p2:c0", snippet: "..." } },
          { dimension: "方法", paper_id: "rag", text: "Retriever-generator joint model.", source: { paper_id: "rag", paper_name: "RAG", page: 2, chunk_id: "rag:p2:c0", snippet: "..." } }
        ],
        [
          { dimension: "数据集", paper_id: "dpr", text: "NQ / TriviaQA / WebQ / CuratedTREC.", source: { paper_id: "dpr", paper_name: "DPR", page: 4, chunk_id: "dpr:p4:c1", snippet: "..." } },
          { dimension: "数据集", paper_id: "fid", text: "NQ / TriviaQA.", source: { paper_id: "fid", paper_name: "FiD", page: 4, chunk_id: "fid:p4:c0", snippet: "..." } },
          { dimension: "数据集", paper_id: "rag", text: "NQ / TriviaQA / WQ / CT.", source: { paper_id: "rag", paper_name: "RAG", page: 6, chunk_id: "rag:p6:c0", snippet: "..." } }
        ],
        [
          { dimension: "评价指标", paper_id: "dpr", text: "Top-k retrieval accuracy, EM.", source: { paper_id: "dpr", paper_name: "DPR", page: 5, chunk_id: "dpr:p5:c0", snippet: "..." } },
          { dimension: "评价指标", paper_id: "fid", text: "Exact Match.", source: { paper_id: "fid", paper_name: "FiD", page: 5, chunk_id: "fid:p5:c0", snippet: "..." } },
          { dimension: "评价指标", paper_id: "rag", text: "EM / F1.", source: { paper_id: "rag", paper_name: "RAG", page: 7, chunk_id: "rag:p7:c0", snippet: "..." } }
        ],
        [
          { dimension: "主要结论", paper_id: "dpr", text: "Outperforms BM25.", source: { paper_id: "dpr", paper_name: "DPR", page: 6, chunk_id: "dpr:p6:c0", snippet: "..." } },
          { dimension: "主要结论", paper_id: "fid", text: "Scales to many passages.", source: { paper_id: "fid", paper_name: "FiD", page: 6, chunk_id: "fid:p6:c0", snippet: "..." } },
          { dimension: "主要结论", paper_id: "rag", text: "Strong on knowledge tasks.", source: { paper_id: "rag", paper_name: "RAG", page: 8, chunk_id: "rag:p8:c0", snippet: "..." } }
        ],
        [
          { dimension: "局限", paper_id: "dpr", text: "Needs labelled pairs.", source: null },
          { dimension: "局限", paper_id: "fid", text: "未找到依据", source: null },
          { dimension: "局限", paper_id: "rag", text: "Heavy indexing cost.", source: { paper_id: "rag", paper_name: "RAG", page: 9, chunk_id: "rag:p9:c0", snippet: "..." } }
        ]
      ]
    },
    trace_id: "mock-compare-0001"
  },
  metadata: {
    ok: true,
    data: [
      { paper_id: "dpr", title: "Dense Passage Retrieval for Open-Domain Question Answering", authors: ["Vladimir Karpukhin", "Barlas Oguz"], year: 2020, venue: "EMNLP 2020", arxiv_id: "2004.04906", pdf_path: "papers/pdf/2004.04906.pdf" },
      { paper_id: "fid", title: "Leveraging Passage Retrieval with Generative Models", authors: ["Gautier Izacard", "Edouard Grave"], year: 2021, venue: "EACL 2021", arxiv_id: "2007.01282", pdf_path: "papers/pdf/2007.01282.pdf" },
      { paper_id: "rag", title: "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks", authors: ["Patrick Lewis"], year: 2020, venue: "NeurIPS 2020", arxiv_id: "2005.11401", pdf_path: "papers/pdf/2005.11401.pdf" },
      { paper_id: "realm", title: "REALM: Retrieval-Augmented Language Model Pre-Training", authors: ["Kelvin Guu"], year: 2020, venue: "ICML 2020", arxiv_id: "2002.08909", pdf_path: "papers/pdf/2002.08909.pdf" },
      { paper_id: "atlas", title: "Atlas: Few-shot Learning with Retrieval Augmented Language Models", authors: ["Gautier Izacard"], year: 2022, venue: "JMLR 2023", arxiv_id: "2208.03299", pdf_path: "papers/pdf/2208.03299.pdf" }
    ],
    trace_id: "mock-meta-0001"
  }
};