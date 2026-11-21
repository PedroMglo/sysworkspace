/* Probe only the five selected GPU device nodes; keep names, SELinux types and errno. */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/xattr.h>
#include <unistd.h>

static void print_type(char *context) {
    char *start = strchr(context, ':');
    if (start) start = strchr(start + 1, ':');
    if (start) {
        ++start;
        size_t len = strcspn(start, ":\n");
        printf("%.*s", (int)len, start);
    } else {
        printf("unknown");
    }
}

int main(void) {
    char context[320] = {0};
    FILE *attr = fopen("/proc/self/attr/current", "r");
    if (attr) {
        if (!fgets(context, sizeof(context), attr)) context[0] = '\0';
        fclose(attr);
    }
    printf("process_type=");
    print_type(context);
    putchar('\n');
    const char *range = context;
    for (int n = 0; n < 3 && range; ++n) {
        range = strchr(range, ':');
        if (range) ++range;
    }
    printf("process_range=%.*s\n", (int)(range ? strcspn(range, "\n") : 0), range ? range : "");
    const char *paths[] = {"/dev/nvidiactl", "/dev/nvidia0", "/dev/nvidia-uvm",
                           "/dev/nvidia-modeset", "/dev/dri/renderD129"};
    for (size_t i = 0; i < sizeof(paths) / sizeof(*paths); i++) {
        struct stat s;
        int sr = stat(paths[i], &s);
        int stat_errno = sr ? errno : 0;
        ssize_t size = getxattr(paths[i], "security.selinux", context, sizeof(context) - 1);
        context[size < 0 ? 0 : size] = '\0';
        int fd = open(paths[i], O_RDWR | O_CLOEXEC);
        int open_errno = fd < 0 ? errno : 0;
        if (fd >= 0) close(fd);
        printf("node=%s stat_errno=%d mode=%04o label=", paths[i], stat_errno,
               sr ? 0 : (unsigned)s.st_mode & 07777);
        print_type(context);
        printf(" open_rdwr_errno=%d\n", open_errno);
    }
    return 0;
}
