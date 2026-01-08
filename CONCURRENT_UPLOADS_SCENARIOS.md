# Concurrent Upload Scenarios - Real-World Examples

## Scenario 1: Same User, Multiple Uploads

**User: john**
- Uploads file1.txt at T=0s
- Uploads file2.txt at T=2s
- Uploads file3.txt at T=4s

### Request Flow

```
Request 1: john uploads file1.txt
├─ generate_unique_task_id('john', 'file1.txt')
│  └─ task_id: john_1735000000000_abc1
│     upload_session: 1735000000000
│
├─ Add to task_progress:
│  └─ task_progress['john_1735000000000_abc1'] = {
│     'progress': 0,
│     'status': 'processing',
│     'upload_session': 1735000000000
│  }
│
├─ Add to task_id_registry:
│  └─ task_id_registry['john_1735000000000_abc1'] = {
│     'created_at': 1735000000.0,
│     'username': 'john',
│     'filename': 'file1.txt',
│     'status': 'active',
│     'upload_session': 1735000000000
│  }
│
├─ Add to active_uploads:
│  └─ active_uploads['john'].add('john_1735000000000_abc1')
│
├─ Queue task:
│  └─ task_queue.put_nowait((task_id, files, user_info))
│
└─ Return to client:
   └─ {'task_id': 'john_1735000000000_abc1', 'upload_session': 1735000000000}

Request 2: john uploads file2.txt (T=2s)
├─ generate_unique_task_id('john', 'file2.txt')
│  └─ task_id: john_1735000002000_def2
│     upload_session: 1735000002000
│
├─ Add to task_progress:
│  └─ task_progress['john_1735000002000_def2'] = {
│     'progress': 0,
│     'status': 'processing',
│     'upload_session': 1735000002000
│  }
│
├─ Queue task independently ✅
│  └─ Now TWO tasks in queue:
│     1. john_1735000000000_abc1
│     2. john_1735000002000_def2
│
└─ Return to client:
   └─ {'task_id': 'john_1735000002000_def2', 'upload_session': 1735000002000}

Request 3: john uploads file3.txt (T=4s)
└─ Same process creates john_1735000004000_ghi3
   └─ Now THREE tasks in queue
```

### Data Structure State After All Requests

```
task_progress = {
    'john_1735000000000_abc1': {
        'progress': 45,
        'status': 'processing',
        'upload_session': 1735000000000,
        'message': 'Processing file...'
    },
    'john_1735000002000_def2': {
        'progress': 20,
        'status': 'processing',
        'upload_session': 1735000002000,
        'message': 'Validating...'
    },
    'john_1735000004000_ghi3': {
        'progress': 0,
        'status': 'processing',
        'upload_session': 1735000004000,
        'message': 'Preparing...'
    }
}

active_uploads = {
    'john': {
        'john_1735000000000_abc1',
        'john_1735000002000_def2',
        'john_1735000004000_ghi3'
    }
}

task_queue = [
    ('john_1735000000000_abc1', [file1_content], user_info),
    ('john_1735000002000_def2', [file2_content], user_info),
    ('john_1735000004000_ghi3', [file3_content], user_info)
]
```

### Worker Processing

```
Worker 1 processes john_1735000000000_abc1
├─ Validates file1.txt
├─ Updates task_progress['john_1735000000000_abc1'] = {progress: 50}
├─ Parses JSON
├─ Updates task_progress['john_1735000000000_abc1'] = {progress: 75}
├─ Inserts to database
├─ Updates task_progress['john_1735000000000_abc1'] = {progress: 100}
└─ Marks task_id_registry['john_1735000000000_abc1'] = {status: 'completed'}

Worker 2 processes john_1735000002000_def2 (in parallel)
├─ Validates file2.txt
├─ Updates task_progress['john_1735000002000_def2'] = {progress: 50}
├─ ... continues independently

Worker 3 processes john_1735000004000_ghi3 (in parallel)
└─ ... continues independently
```

### Client Progress Polling

```
Client polls all three uploads simultaneously:

GET /progress-status/john_1735000000000_abc1
→ {'progress': 100, 'status': 'completed', 'upload_session': 1735000000000}

GET /progress-status/john_1735000002000_def2
→ {'progress': 65, 'status': 'processing', 'upload_session': 1735000002000}

GET /progress-status/john_1735000004000_ghi3
→ {'progress': 15, 'status': 'processing', 'upload_session': 1735000004000}

Result: User sees all 3 uploads with independent progress
```

---

## Scenario 2: Multiple Users, Concurrent Uploads

**Timeline:**
- T=0s: User A uploads file
- T=0.5s: User B uploads file
- T=1s: User C uploads file
- T=1.5s: User A uploads another file

### All Uploads Run in Parallel

```
Time  │ Worker 1           │ Worker 2           │ Worker 3           │ Worker 4
──────┼────────────────────┼────────────────────┼────────────────────┼────────────
0s    │ Start: user_a_f1   │ (idle)             │ (idle)             │ (idle)
      │                    │                    │                    │
0.5s  │ user_a_f1 (50%)    │ Start: user_b_f1   │ (idle)             │ (idle)
      │                    │                    │                    │
1s    │ user_a_f1 (75%)    │ user_b_f1 (50%)    │ Start: user_c_f1   │ (idle)
      │                    │                    │                    │
1.5s  │ user_a_f1 (100%)   │ user_b_f1 (75%)    │ user_c_f1 (50%)    │ Wait: user_a_f2
      │ ✓ Complete         │                    │                    │
      │                    │                    │                    │
2s    │ Start: user_a_f2   │ user_b_f1 (95%)    │ user_c_f1 (75%)    │ (idle)
      │                    │                    │                    │
2.5s  │ user_a_f2 (50%)    │ user_b_f1 (100%)   │ user_c_f1 (100%)   │ (idle)
      │                    │ ✓ Complete         │ ✓ Complete         │
      │                    │                    │                    │
3s    │ user_a_f2 (75%)    │ (idle)             │ (idle)             │ (idle)
      │                    │                    │                    │
3.5s  │ user_a_f2 (100%)   │ (idle)             │ (idle)             │ (idle)
      │ ✓ Complete         │                    │                    │
```

### Data Structure at T=2s (Peak Load)

```
task_progress = {
    'user_a_1735000000000_abc1': {progress: 100, status: 'completed'},
    'user_a_1735000001500_def2': {progress: 50, status: 'processing'},
    'user_b_1735000000500_ghi3': {progress: 95, status: 'processing'},
    'user_c_1735000001000_jkl4': {progress: 75, status: 'processing'}
}

active_uploads = {
    'user_a': {
        'user_a_1735000000000_abc1',     # Completed
        'user_a_1735000001500_def2'      # In progress
    },
    'user_b': {
        'user_b_1735000000500_ghi3'      # In progress
    },
    'user_c': {
        'user_c_1735000001000_jkl4'      # In progress
    }
}

task_queue = [
    ('user_a_1735000001500_def2', ..., ...),  # Currently being processed
    ('user_b_1735000000500_ghi3', ..., ...),  # Currently being processed
    ('user_c_1735000001000_jkl4', ..., ...),  # Currently being processed
    # user_a_f1 already removed from queue (completed)
]
```

---

## Scenario 3: Queue Full - Handling Backpressure

**Situation**: 1,000 tasks queued, all 4 workers busy

```
User D attempts upload:

Request: POST /upload-big-size
├─ generate_unique_task_id('user_d', 'large_file.txt')
│  └─ task_id: user_d_1735000005000_xyz9
│
├─ Try to queue:
│  └─ task_queue.put_nowait((task_id, files, user_info))
│     Queue is at max size (1000)
│     → queue.Full exception raised
│
├─ Handle queue full error:
│  └─ Remove progress entry
│  └─ Mark task as error
│  └─ Clean up task registry
│
└─ Return error to user:
   └─ {
      'success': False,
      'error': 'Antrean upload penuh. Silakan coba lagi nanti.'
      (Queue is full. Please try again later.)
   }

User D's upload rejected gracefully ✅
Application doesn't crash ✅
User notified with helpful message ✅
```

---

## Scenario 4: Long-Running Upload with Progress Updates

**User A uploads a large file (5GB equivalent in simulation)**

```
Timeline of progress updates:

T=0s:   task_id: user_a_1735000000000_abc1
        ├─ status: 'processing'
        ├─ progress: 0
        └─ message: 'Mempersiapkan upload...'

T=1s:   ├─ progress: 5
        ├─ message: 'Memvalidasi file...'
        └─ (Worker 1 validating)

T=2s:   ├─ progress: 15
        ├─ message: 'Mengekstrak JSON...'
        └─ (Worker 1 parsing)

T=3s:   ├─ progress: 30
        ├─ message: 'Memproses data debitur...'
        └─ (Worker 1 processing data)

T=4s:   ├─ progress: 60
        ├─ message: 'Menyimpan ke database...'
        └─ (Worker 1 inserting)

T=5s:   ├─ progress: 85
        ├─ message: 'Membersihkan...'
        └─ (Worker 1 cleanup)

T=6s:   ├─ progress: 100
        ├─ status: 'completed'
        ├─ message: 'Upload berhasil diproses'
        └─ (Worker 1 finished)

Client sees smooth progress from 0 to 100% ✅
Each update is thread-safe ✅
No interference from other uploads ✅
```

---

## Scenario 5: Error During Upload - Other Uploads Unaffected

**Multiple uploads, one fails**

```
User A Upload 1: Processing normally
├─ progress: 45%
└─ status: 'processing'

User B Upload: VALIDATION ERROR
├─ JSON parsing fails
├─ Exception caught in process_files_worker()
├─ Rollback triggered (if DB transaction started)
├─ task_progress[task_id]['status'] = 'error'
├─ task_id_registry[task_id]['status'] = 'error'
├─ task_results[task_id] = {status: 'error', message: '...'}
└─ ✅ Other uploads continue unaffected

User C Upload 2: Processing normally
├─ progress: 70%
└─ status: 'processing'

Result:
├─ User A: Continue normally (Worker 1 still processing)
├─ User B: Error notification (got error result)
├─ User C: Continue normally (Worker 3 still processing)
└─ No cascade failures ✅
```

---

## Scenario 6: Auto-Cleanup of Completed Tasks

**Background cleanup runs every 60 seconds**

```
Initial state (T=0):
├─ task_progress has 500 entries
├─ task_id_registry has 200 entries
└─ active_uploads tracks 50 active uploads

After 5 minutes (T=300):
├─ Cleanup runs (every 60s)
├─ Removes completed tasks > 5 min old
├─ task_progress reduced from 500 to 150 entries
├─ active_uploads updated (cleaned references)
└─ Memory freed ✅

After 2 hours (T=7200):
├─ Cleanup runs periodically
├─ Removes registry entries > 2 hours old
├─ task_id_registry reduced from 200 to 50 entries
├─ Even error tasks cleaned after retention period
└─ Memory efficiency maintained ✅

Result: Memory doesn't grow unbounded ✅
Old tasks automatically removed ✅
Active tasks preserved ✅
```

---

## Scenario 7: High Concurrency - 4 Workers vs 20 Uploads

**Queue has 20 tasks, 4 workers**

```
Queue State:
[Upload1, Upload2, Upload3, Upload4, Upload5, ..., Upload20]

Worker Allocation:
├─ Worker 1: Processing Upload1 (60% complete)
├─ Worker 2: Processing Upload2 (30% complete)
├─ Worker 3: Processing Upload3 (10% complete)
└─ Worker 4: Processing Upload4 (5% complete)

Waiting in Queue:
└─ Upload5 through Upload20 waiting (16 tasks queued)

As workers finish:
├─ Worker 1 finishes Upload1 (100%)
│  └─ Picks up Upload5 from queue
├─ Worker 2 finishes Upload2 (100%)
│  └─ Picks up Upload6 from queue
└─ ... continues until all 20 completed

Result:
├─ All 20 uploads eventually processed ✅
├─ Queue never empty (work always available) ✅
├─ No upload lost or rejected ✅
├─ Throughput: 4 uploads in parallel ✅
```

---

## Scenario 8: Monitoring Multiple Uploads

**Dashboard shows real-time status of all uploads**

```
GET /api/upload-data
→ Response includes:

{
  "recordsTotal": 500,
  "recordsFiltered": 500,
  "data": [
    {
      "namaFileUpload": "Upload_A_Session_1",
      "periodeData": "Januari 2025",
      "uploadDate": "2025-01-08 14:30",
      "progress": "100%",
      "status": "✓ Completed",
      "downloadUrl": "/download_upload?..."
    },
    {
      "namaFileUpload": "Upload_B_Session_1",
      "periodeData": "-",
      "uploadDate": "2025-01-08 14:32",
      "progress": "65%",
      "status": "⟳ Processing",
      "message": "Menyimpan ke database..."
    },
    {
      "namaFileUpload": "Upload_C_Session_1",
      "periodeData": "-",
      "uploadDate": "2025-01-08 14:33",
      "progress": "15%",
      "status": "⟳ Processing",
      "message": "Memproses data..."
    },
    {
      "namaFileUpload": "Upload_A_Session_2",
      "periodeData": "-",
      "uploadDate": "2025-01-08 14:35",
      "progress": "0%",
      "status": "⌛ Queued",
      "message": "Menunggu diproses..."
    }
  ],
  "inProgressTasks": [
    "user_b_xxx_def2",
    "user_c_xxx_ghi3",
    "user_a_xxx_jkl4"
  ]
}

Each upload shown independently ✅
Real-time progress updates ✅
Completed uploads separated ✅
Queued uploads visible ✅
```

---

## Summary: Concurrent Upload Support

| Aspect | Supported | How |
|--------|-----------|-----|
| Multiple uploads same user | ✅ Yes | Each gets unique task_id |
| Multiple uploads different users | ✅ Yes | Tracked per user in active_uploads |
| Simultaneous processing | ✅ Yes | 4 worker threads process in parallel |
| Independent progress | ✅ Yes | task_progress[task_id] for each |
| Thread safety | ✅ Yes | Locks protect shared data |
| Error isolation | ✅ Yes | Failed upload doesn't affect others |
| Memory management | ✅ Yes | Auto-cleanup every 60 seconds |
| High load handling | ✅ Yes | Queue up to 1,000 tasks |
| Backpressure handling | ✅ Yes | Graceful error when queue full |
| Real-time monitoring | ✅ Yes | Progress endpoint and API |

**Overall Assessment**: ✅ **FULLY SUPPORTED FOR PRODUCTION USE**

