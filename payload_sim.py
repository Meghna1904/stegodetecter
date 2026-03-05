
import sys
import random
import time

def execute_behavior(tag):
    if tag == "DATA_EXFIL":
        print("Network: outbound socket")
        print("DNS Query: backup-server.com")

    elif tag == "RANSOM_SIM":
        print("File System: Encrypting files")
        print("Registry: Encryption key modified")

    elif tag == "BACKDOOR_INIT":
        print("Process: Spawned listener.exe")
        print("Network: Listening on port 4444")

    elif tag == "PERSIST_RUNKEY":
        print("Registry: Startup Key added")

    elif tag == "BOMB_DELAYED":
        print("Sleep calls detected")
        time.sleep(0.5)

    elif tag == "RECON_DISCOVERY":
        print("System: Enumerating processes")

    elif tag == "TEMP_DROPPER":
        print("File System: Dropping temporary executable")

    elif tag == "SPYWARE_LOG":
        print("Process: Keylogger process detected")


def execute_benign_noise():
    print("System: Idle process activity")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "clean"
    tags_str = sys.argv[2] if len(sys.argv) > 2 else ""
    tags = tags_str.split("|") if tags_str else []

    if mode == "stego":
        for t in tags:
            execute_behavior(t)
    else:
        execute_benign_noise()
