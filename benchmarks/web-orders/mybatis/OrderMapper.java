package sample.orders;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
interface OrderMapper {
    int cancelPaid(@Param("id") long id);
}
