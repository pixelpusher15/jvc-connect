"""Local Windows stand-in for resource so the HA test plugin imports. Not used on Linux."""

RLIMIT_NOFILE = 7
RLIM_INFINITY = -1


def getrlimit(resource):
    return (1024, 4096)


def setrlimit(resource, limits):
    return None
