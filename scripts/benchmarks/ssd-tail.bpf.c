#include <uapi/linux/ptrace.h>
#include <linux/blk-mq.h>
#include <linux/blkdev.h>

struct op_stat {
    u64 enter, leave, issue, complete, wake, run;
    u32 issued, completed, wakes, switches, error;
};
struct phase_state { u32 op, active; };
BPF_ARRAY(state, struct phase_state, 1);
BPF_HASH(ops, u32, struct op_stat, 4096);
BPF_HASH(inflight, struct request *, u32, 32);

TRACEPOINT_PROBE(syscalls, sys_enter_pread64) {
    if ((u32)bpf_get_current_pid_tgid() != TARGET_TID || args->fd != 73 || args->count != 4096)
        return 0;
    u32 zero = 0;
    struct phase_state *s = state.lookup(&zero);
    if (!s) return 0;
    s->op++;
    struct op_stat v = {};
    v.enter = bpf_ktime_get_ns();
    ops.update(&s->op, &v);
    s->active = 1;
    return 0;
}

TRACEPOINT_PROBE(syscalls, sys_exit_pread64) {
    if ((u32)bpf_get_current_pid_tgid() != TARGET_TID) return 0;
    u32 zero = 0;
    struct phase_state *s = state.lookup(&zero);
    if (!s || !s->active) return 0;
    struct op_stat *v = ops.lookup(&s->op);
    if (v) {
        v->leave = bpf_ktime_get_ns();
        if (args->ret != 4096) v->error++;
    }
    s->active = 0;
    return 0;
}

RAW_TRACEPOINT_PROBE(block_rq_issue) {
    if ((u32)bpf_get_current_pid_tgid() != TARGET_TID) return 0;
    u32 zero = 0;
    struct phase_state *s = state.lookup(&zero);
    if (!s || !s->active) return 0;
    struct request *rq = (struct request *)ctx->args[0];
    unsigned flags = 0, len = 0;
    bpf_probe_read_kernel(&flags, sizeof(flags), &rq->cmd_flags);
    bpf_probe_read_kernel(&len, sizeof(len), &rq->__data_len);
    if ((flags & REQ_OP_MASK) != REQ_OP_READ || (flags & REQ_META) || len != 4096)
        return 0;
    struct request_queue *q = NULL;
    struct gendisk *disk = NULL;
    int major = -1, minor = -1;
    bpf_probe_read_kernel(&q, sizeof(q), &rq->q);
    if (!q) return 0;
    bpf_probe_read_kernel(&disk, sizeof(disk), &q->disk);
    if (!disk) return 0;
    bpf_probe_read_kernel(&major, sizeof(major), &disk->major);
    bpf_probe_read_kernel(&minor, sizeof(minor), &disk->first_minor);
    if (major != DISK_MAJOR || minor != DISK_MINOR) return 0;
    struct op_stat *v = ops.lookup(&s->op);
    if (v) {
        v->issued++;
        if (v->issued == 1) v->issue = bpf_ktime_get_ns();
        inflight.update(&rq, &s->op);
    }
    return 0;
}

RAW_TRACEPOINT_PROBE(block_rq_complete) {
    struct request *rq = (struct request *)ctx->args[0];
    u32 *id = inflight.lookup(&rq);
    if (!id) return 0;
    struct op_stat *v = ops.lookup(id);
    if (v) {
        v->completed++;
        v->complete = bpf_ktime_get_ns();
        if (ctx->args[1] || ctx->args[2] != 4096) v->error++;
    }
    inflight.delete(&rq);
    return 0;
}

TRACEPOINT_PROBE(sched, sched_wakeup) {
    if (args->pid != TARGET_TID) return 0;
    u32 zero = 0;
    struct phase_state *s = state.lookup(&zero);
    if (!s || !s->active) return 0;
    struct op_stat *v = ops.lookup(&s->op);
    if (v) {
        v->wakes++;
        v->wake = bpf_ktime_get_ns();
    }
    return 0;
}

TRACEPOINT_PROBE(sched, sched_switch) {
    if (args->next_pid != TARGET_TID) return 0;
    u32 zero = 0;
    struct phase_state *s = state.lookup(&zero);
    if (!s || !s->active) return 0;
    struct op_stat *v = ops.lookup(&s->op);
    if (v) {
        v->switches++;
        v->run = bpf_ktime_get_ns();
    }
    return 0;
}
