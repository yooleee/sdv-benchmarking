/* Read Darwin's TCP send cursors for a connected socket's exact four-tuple.
 * The system SDK supplies the layout. Only the matching connection is returned.
 */
#include <arpa/inet.h>
#include <sys/socket.h>
#include <sys/socketvar.h>
#include <sys/sysctl.h>
#include <netinet/in_pcb.h>
#include <netinet/tcp_var.h>
#include <errno.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

/* Return 1 for a match, 0 if the socket disappeared, or a negative errno. */
int tcp_progress(int family, const char *local, int local_port, const char *peer,
                 int peer_port, uint32_t *out) {
    unsigned char local_addr[16], peer_addr[16];
    if (inet_pton(family, local, local_addr) != 1 || inet_pton(family, peer, peer_addr) != 1)
        return -EINVAL;

    const char *name = "net.inet.tcp.pcblist64";
    size_t size = 0;
    if (sysctlbyname(name, NULL, &size, NULL, 0) < 0)
        return -errno;
    /* Connections can open between sizing and reading the table. */
    size = size * 2 + sizeof(struct xtcpcb64);
    char *buffer = malloc(size);
    if (!buffer)
        return -ENOMEM;

    int result = 0;
    if (sysctlbyname(name, buffer, &size, NULL, 0) < 0) {
        result = -errno;
    } else {
        for (size_t offset = 0; offset + sizeof(uint32_t) <= size;) {
            uint32_t len;
            memcpy(&len, buffer + offset, sizeof(len));
            if (len < sizeof(len) || len > size - offset) {
                result = -EINVAL;
                break;
            }
            if (len == sizeof(struct xtcpcb64)) {
                const struct xtcpcb64 *tcp = (const void *)(buffer + offset);
                const struct xinpcb64 *ip = &tcp->xt_inpcb;
                int v4 = family == AF_INET;
                const void *src = v4 ? (const void *)&ip->inp_laddr : (const void *)&ip->in6p_laddr;
                const void *dst = v4 ? (const void *)&ip->inp_faddr : (const void *)&ip->in6p_faddr;
                if ((ip->inp_vflag & (v4 ? INP_IPV4 : INP_IPV6)) &&
                    ntohs(ip->inp_lport) == local_port && ntohs(ip->inp_fport) == peer_port &&
                    memcmp(src, local_addr, v4 ? 4 : 16) == 0 &&
                    memcmp(dst, peer_addr, v4 ? 4 : 16) == 0) {
                    out[0] = tcp->snd_una;
                    out[1] = tcp->snd_max;
                    out[2] = tcp->t_state;
                    result = 1;
                    break;
                }
            }
            offset += len;
        }
    }
    free(buffer);
    return result;
}
