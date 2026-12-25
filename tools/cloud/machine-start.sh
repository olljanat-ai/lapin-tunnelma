# shellcheck shell=bash
# Runs on the rented machine at its start, after render.sh has put KEY and DEADLINE in front of this.
# First the guard: it removes the machine after the time limit, or when GitHub has not visited it for an hour.
# So a forgotten machine cannot go on costing money. vast.ai gives CONTAINER_ID and a key for this machine only.
mkdir -p /render/done /root/.ssh
# After a restart of the machine nothing is running, and a half-written picture may be left.
rm -rf /render/ready /render/started /render/exit /render/frames
touch /render/visited
cat > /render/guard.sh <<EOF
while sleep 60; do
  # vast.ai may write its own list of keys over the one below.
  grep -qF "$KEY" /root/.ssh/authorized_keys || echo "$KEY" >>/root/.ssh/authorized_keys
  now=\$(date +%s)
  if ((now > $DEADLINE || now - \$(stat -c %Y /render/visited) > 3600)); then
    curl -fsS -X DELETE -H "Authorization: Bearer $CONTAINER_API_KEY" "https://console.vast.ai/api/v0/instances/$CONTAINER_ID/"
  fi
done
EOF
nohup bash /render/guard.sh >/render/guard.log 2>&1 &

grep -qF "$KEY" /root/.ssh/authorized_keys 2>/dev/null || echo "$KEY" >>/root/.ssh/authorized_keys
chown -R root:root /root/.ssh
chmod 700 /root/.ssh
chmod 600 /root/.ssh/authorized_keys
touch /root/.no_auto_tmux
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get -o DPkg::Lock::Timeout=300 install -yq curl ca-certificates rsync xz-utils \
  libxrender1 libxxf86vm1 libxfixes3 libxi6 libxkbcommon0 libsm6 libice6 libgl1 libegl1 && touch /render/ready
