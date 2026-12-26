/* Minimal, model-matched Clevo WMI fan interface for Thunderobot 911 Plus.
 * Fan telemetry and writes use the same Clevo WMI methods as tuxedo-io.
 */
#include <linux/module.h>
#include <linux/ioctl.h>
#include <linux/types.h>
#include <linux/dmi.h>
#include <linux/device.h>
#include <linux/fs.h>
#include <linux/cdev.h>
#include <linux/uaccess.h>
#include <linux/delay.h>
#include <linux/version.h>
#include <linux/mutex.h>
#include "clevo_interfaces.h"

#define R_FAN1 _IOR(0xed, 0x10, __u32)
#define R_FAN2 _IOR(0xed, 0x11, __u32)
#define W_FAN  _IOW(0xee, 0x10, __u32)
#define W_AUTO _IOW(0xee, 0x11, __u32)

static dev_t devno;
static struct cdev fan_cdev;
static struct class *fan_class;
static DEFINE_MUTEX(fan_lock);
static bool manual_active;

static long fan_ioctl_locked(struct file *f, unsigned int cmd, unsigned long arg)
{
	u32 data = 0, status;
	int ret;
	switch (cmd) {
	case R_FAN1:
		status = clevo_evaluate_method(0x63, 0, &data);
		break;
	case R_FAN2:
		status = clevo_evaluate_method(0x64, 0, &data);
		break;
	case W_FAN:
		if (copy_from_user(&data, (void __user *)arg, sizeof(data)))
			return -EFAULT;
		if (data != 100)
			return -EINVAL;
		ret = clevo_evaluate_method(0x68, 0xffffffffU, NULL);
		if (ret) return ret;
		manual_active = true;
		msleep(150);
		return 0;
	case W_AUTO:
		if (copy_from_user(&data, (void __user *)arg, sizeof(data)))
			return -EFAULT;
		if (data != 1) return -EINVAL;
		ret = clevo_evaluate_method(0x69, 0x0f, NULL);
		if (!ret) manual_active = false;
		return ret;
	default:
		return -ENOTTY;
	}
	if (status) return -EIO;
	return copy_to_user((void __user *)arg, &data, sizeof(data)) ? -EFAULT : 0;
}

static long fan_ioctl(struct file *f, unsigned int cmd, unsigned long arg)
{
	long ret;
	mutex_lock(&fan_lock);
	ret = fan_ioctl_locked(f, cmd, arg);
	mutex_unlock(&fan_lock);
	return ret;
}

static const struct file_operations fan_fops = {
	.owner = THIS_MODULE,
	.unlocked_ioctl = fan_ioctl,
};

static int __init fan_init(void)
{
	int ret;
	if (!dmi_match(DMI_BOARD_NAME, "NH79HX-H"))
		return -ENODEV;
	ret = alloc_chrdev_region(&devno, 0, 1, "thunderobot-control");
	if (ret) return ret;
	cdev_init(&fan_cdev, &fan_fops);
	ret = cdev_add(&fan_cdev, devno, 1);
	if (ret) goto unregister;
#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 4, 0)
	fan_class = class_create(THIS_MODULE, "thunderobot-control");
#else
	fan_class = class_create("thunderobot-control");
#endif
	if (IS_ERR(fan_class)) { ret = PTR_ERR(fan_class); goto del_cdev; }
	if (IS_ERR(device_create(fan_class, NULL, devno, NULL, "thunderobot-fans"))) {
		ret = -EINVAL;
		class_destroy(fan_class);
		goto del_cdev;
	}
	return 0;
del_cdev:
	cdev_del(&fan_cdev);
unregister:
	unregister_chrdev_region(devno, 1);
	return ret;
}

static void __exit fan_exit(void)
{
	if (manual_active && clevo_evaluate_method(0x69, 0x0f, NULL))
		pr_warn("thunderobot-fans: could not restore automatic mode\n");
	device_destroy(fan_class, devno);
	class_destroy(fan_class);
	cdev_del(&fan_cdev);
	unregister_chrdev_region(devno, 1);
}
module_init(fan_init);
module_exit(fan_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Thunderobot 911 Plus Clevo fan interface");
