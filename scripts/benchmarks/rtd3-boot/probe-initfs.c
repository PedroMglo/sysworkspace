// SPDX-License-Identifier: GPL-2.0-only
// Bounded packaging/API probe. Never binds hardware or stays loaded.
#include <linux/module.h>
#include <linux/kthread.h>
#include <linux/fs.h>
#include <linux/fs_struct.h>
#include <linux/completion.h>
#include <linux/sched.h>

static DECLARE_COMPLETION(observed);

static int probe_worker(void *unused)
{
    const char *path = "/sys/bus/pci/devices/0000:c4:00.0/config";
    struct file *file;
    long plain, scoped;
    bool sysfs = false;

    file = filp_open(path, O_RDONLY, 0);
    plain = IS_ERR(file) ? PTR_ERR(file) : 0;
    if (!IS_ERR(file))
        filp_close(file, NULL);
    scoped_with_init_fs()
        file = filp_open(path, O_RDONLY, 0);
    scoped = IS_ERR(file) ? PTR_ERR(file) : 0;
    if (!IS_ERR(file)) {
        sysfs = file->f_inode && file->f_inode->i_sb &&
                !strcmp(file->f_inode->i_sb->s_id, "sysfs");
        filp_close(file, NULL);
    }
    pr_info("sysworkspace_initfs_probe: plain=%ld scoped=%ld sysfs=%d\n",
            plain, scoped, sysfs);
    complete(&observed);
    // Keep this module's code alive until the init task joins the worker.
    for (;;) {
        set_current_state(TASK_INTERRUPTIBLE);
        if (kthread_should_stop())
            break;
        schedule();
    }
    __set_current_state(TASK_RUNNING);
    return 0;
}

static int __init probe_init(void)
{
    struct task_struct *task = kthread_run(probe_worker, NULL, "sw_initfs_probe");
    if (IS_ERR(task))
        return PTR_ERR(task);
    wait_for_completion(&observed);
    kthread_stop(task);
    return -EAGAIN; // Deliberately never remain loaded.
}

module_init(probe_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Bounded Sysworkspace init-fs and module packaging test");
