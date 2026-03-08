# memory_faiss.py
import faiss
import numpy as np

class VectorMemory:
    def __init__(self, dim=512):
        self.dim = dim
        self.index = faiss.IndexFlatL2(dim)
        self.metadatas = []

    def add(self, vector, metadata=None):
        vector = np.array(vector, dtype=np.float32)
        if vector.ndim == 1:
            vector = vector.reshape(1, -1)
        self.index.add(vector)
        self.metadatas.append(metadata)

    def search(self, vector, k=3):
        vector = np.array(vector, dtype=np.float32)
        if vector.ndim == 1:
            vector = vector.reshape(1, -1)
        D, I = self.index.search(vector, k)
        results = []
        for idx in I[0]:
            if idx < len(self.metadatas):
                results.append(self.metadatas[idx])
        return results