KDIR ?= /lib/modules/$(shell uname -r)/build
KBUILD_EXTRA_SYMBOLS ?= $(HOME)/Downloads/tuxedo-keyboard/Module.symvers
obj-m := tuxedo_io_fans.o
ccflags-y += -I$(HOME)/Downloads/tuxedo-keyboard/src

all:
	$(MAKE) LLVM=1 -C $(KDIR) M=$(CURDIR) KBUILD_EXTRA_SYMBOLS=$(KBUILD_EXTRA_SYMBOLS) modules

clean:
	$(MAKE) -C $(KDIR) M=$(CURDIR) clean
