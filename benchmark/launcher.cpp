//launcher.cpp : Linux/macOS icin olcum baslaticisi (/usr/bin/time ile ayni mantik)
//
// Kullanim: launcher <result_file> <program> [arguments...]
// Programi calistirir, bitince tepe bellegi ve islemci suresini sonuc dosyasina yazar.
//
// Neden gerekli: Linux'ta bir surecin ru_maxrss degeri, exec'ten onceki bellek
// goruntusunu de kapsar. Python'dan dogrudan baslatilan her surec Python'un
// ~18 MB'lik goruntusunu miras alir ve kucuk programlarin gercek bellegi
// gorunmez. Bu baslatici cok kucuk oldugu icin olcumu bozmaz.

#include <cstdio>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char *argv[])
{
    if (argc < 3)
    {
        fprintf(stderr, "Usage: %s <result_file> <program> [arguments...]\n", argv[0]);
        return 2;
    }

    pid_t pid = fork();
    if (pid < 0)
    {
        perror("fork");
        return 2;
    }
    if (pid == 0)
    {
        execvp(argv[2], &argv[2]);
        perror("execvp");
        _exit(127);
    }

    int status = 0;
    struct rusage ru;
    if (wait4(pid, &status, 0, &ru) < 0)
    {
        perror("wait4");
        return 2;
    }

#ifdef __APPLE__
    double peakKb = ru.ru_maxrss / 1024.0;     // macOS: bayt
#else
    double peakKb = (double)ru.ru_maxrss;      // Linux: KB
#endif

    FILE *f = fopen(argv[1], "w");
    if (f)
    {
        fprintf(f, "peak_kb=%.0f user_s=%.6f sys_s=%.6f\n", peakKb,
                ru.ru_utime.tv_sec + ru.ru_utime.tv_usec / 1e6,
                ru.ru_stime.tv_sec + ru.ru_stime.tv_usec / 1e6);
        fclose(f);
    }

    if (WIFEXITED(status))
        return WEXITSTATUS(status);
    return 1;
}
