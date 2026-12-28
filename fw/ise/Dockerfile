# Runtime for Xilinx ISE 14.7 command-line tools (xst, ngdbuild, map, par, bitgen).
# ISE itself is not in this image: it is installed into the Docker volume "ise147", mounted at /opt/Xilinx.
# Ubuntu 14.04 is the newest base ISE 14.7 is known to work on. It gets no security updates, so the container
# runs without internet access (see ise.sh).
FROM ubuntu:14.04@sha256:881afbae521c910f764f7187dbfbca3cc10c26f8bafa458c76dda009a901c29d

RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      libncurses5 libstdc++5 libstdc++6 libx11-6 libglib2.0-0 libsm6 libice6 libxi6 libxm4 libxp6 libxrender1 \
      libxrandr2 libfreetype6 libfontconfig1 libxcursor1 libxtst6 libxft2 make gcc libc6-dev \
 && rm -rf /var/lib/apt/lists/*

# (gcc and libc6-dev are for the ISim simulator, which compiles testbenches)

# ISE scripts call "sh" and expect bash behaviour
RUN ln -sf bash /bin/sh

ENV LANG=C LC_ALL=C HOME=/work/.home XILINXD_LICENSE_FILE=/license/Xilinx.lic
WORKDIR /work
CMD ["bash"]
