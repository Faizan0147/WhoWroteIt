import http from './http'

const USE_MOCK = true

const MOCK_RESULT = {
  filename: 'assignment2_solver.py',
  assignment_title: 'Sorting & Recursion Lab',
  aggregate_verdict: 'Needs_Review',
  aggregate_confidence: 0.74,
  plagiarism_score: 38,
  functions: [
    {
      name: 'merge_sort',
      predicted_label: 'AI_Generated',
      confidence_score: 0.91,
      flagged: true,
      needs_review: false,
      line_count: 28,
      snippet: 'def merge_sort(arr):\n    if len(arr) <= 1:\n        return arr\n    mid = len(arr) // 2\n    ...',
    },
    {
      name: 'partition',
      predicted_label: 'Human',
      confidence_score: 0.82,
      flagged: false,
      needs_review: false,
      line_count: 16,
      snippet: 'def partition(a, lo, hi):\n    pivot = a[hi]\n    i = lo\n    for j in range(lo, hi):\n        ...',
    },
    {
      name: 'quick_sort',
      predicted_label: 'Human',
      confidence_score: 0.58,
      flagged: false,
      needs_review: true,
      line_count: 12,
      snippet: 'def quick_sort(a, lo=0, hi=None):\n    if hi is None:\n        hi = len(a) - 1\n    ...',
    },
    {
      name: 'demo',
      predicted_label: 'Human',
      confidence_score: 0.88,
      flagged: false,
      needs_review: false,
      line_count: 8,
      snippet: 'def demo():\n    data = [5, 1, 9, 3]\n    print(merge_sort(data))\n',
    },
  ],
  similar_submissions: [
    {
      student: 's21xxxx',
      similarity: 72,
      matched_function: 'merge_sort',
    },
  ],
}

/** Analyze a .py file (mock demo or live upload when wired). */
export async function analyzePythonFile({ file, assignmentId }) {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 2200))
    return {
      ...MOCK_RESULT,
      filename: file?.name || MOCK_RESULT.filename,
      submission_id: `mock-${Date.now()}`,
      assignment_id: assignmentId || 'mock-assignment',
    }
  }

  const form = new FormData()
  form.append('file', file)
  const { data } = await http.post(`/assignments/${assignmentId}/submissions`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function listAssignments() {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 300))
    return [
      {
        assignment_id: 'a1',
        title: 'Sorting & Recursion Lab',
        description: 'Implement merge sort and quick sort.',
        due_date: '2026-12-15',
      },
      {
        assignment_id: 'a2',
        title: 'Graph Traversal',
        description: 'BFS / DFS on adjacency lists.',
        due_date: '2026-12-22',
      },
    ]
  }

  const { data } = await http.get('/assignments')
  return data
}

export async function getMySubmissions() {
  if (USE_MOCK) {
    return []
  }
  const { data } = await http.get('/me/submissions')
  return data
}
